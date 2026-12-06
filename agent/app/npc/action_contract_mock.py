"""In-process request/receipt scenarios for #78, driven by host-projected inputs."""

from copy import deepcopy
from dataclasses import dataclass
from uuid import uuid4

from .contracts import ContractError, Contracts, Record

RESPONDER_SECONDS = 5
FINALIZE_AFTER_SECONDS = 30
MESSAGES = {
    "INVALID_REQUEST": "공통 계약에 맞는 입력이 필요합니다.",
    "SESSION_MISMATCH": "현재 세션에서 다시 시도해 주세요.",
    "FORBIDDEN": "현재 권한으로 이 요청을 처리할 수 없습니다.",
    "REQUEST_CONFLICT": "같은 요청 ID의 입력이 달라졌습니다.",
    "STALE_STATE": "최신 공개 상태를 확인해 주세요.",
    "UNAVAILABLE": "현재 조사할 수 없는 대상입니다.",
    "EVIDENCE_NOT_ACQUIRED": "현재 사용할 수 없는 증거입니다.",
    "NOT_HERE": "현재 장소에서 이 행동을 할 수 없습니다.",
    "RESPONSE_UNAVAILABLE": "현재 요청의 응답을 확인할 수 없습니다.",
}


def _error(code: str) -> Record:
    return {"code": code, "message": MESSAGES[code]}


def _reject(request_id: str | None, code: str) -> Record:
    result = {"status": "rejected", "error": _error(code)}
    if request_id is not None:
        result["requestId"] = request_id
    return result


def _failure(request_id: str, application: str) -> Record:
    return {
        "status": "failed",
        "requestId": request_id,
        "error": _error("RESPONSE_UNAVAILABLE"),
        "application": application,
    }


@dataclass
class RequestRecord:
    operation: str
    request: Record
    started: float
    worker: object | None = None
    receipt: Record | None = None
    finalized: bool = False


class ActionContractMock:
    """Evaluate two representative writes with an in-memory journal and a supplied clock."""

    def __init__(self, session_id: str, *, contracts: Contracts | None = None):
        self.contracts = contracts or Contracts()
        self.session_id = session_id
        self.state_version = 0
        self.place = "square"
        self.visible_npcs = {"npc-witness": "square", "npc-away": "clinic"}
        self.visible_objects = {"public-object": "square", "distant-object": "clinic"}
        self.acquired_evidence = {"E01"}
        self.may_invoke = True
        self.may_write = True
        self.may_lookup = True
        self._journal: dict[tuple[str, str, str], RequestRecord] = {}
        self.applied_event_ids: list[str] = []

    def _key(self, actor_id: str, request: Record) -> tuple[str, str, str]:
        return self.session_id, actor_id, request["requestId"]

    def _preconditions(self, request: Record) -> str | None:
        if request.get("expectedStateVersion", self.state_version) != self.state_version:
            return "STALE_STATE"
        if not self.may_invoke or not self.may_write:
            return "FORBIDDEN"
        action = request["action"]
        if action["type"] == "inspect":
            target_place = self.visible_objects.get(action["objectId"])
            if target_place is None:
                return "UNAVAILABLE"
        else:
            if action["evidenceId"] not in self.acquired_evidence:
                return "EVIDENCE_NOT_ACQUIRED"
            target_place = self.visible_npcs.get(action["npcId"])
            if target_place is None:
                return "UNAVAILABLE"
        return "NOT_HERE" if target_place != self.place else None

    def submit(
        self,
        actor_id: str,
        request: Record,
        *,
        operation: str,
        now: float = 0,
        worker: object | None = None,
        not_sent: bool = False,
    ) -> Record:
        """Receive a fixture write; a worker token models a response still in progress."""
        if isinstance(request, dict) and isinstance(request.get("action"), dict):
            request = {
                **request,
                "action": {
                    name: value.strip() if isinstance(value, str) else value
                    for name, value in request["action"].items()
                },
            }
        try:
            self.contracts.validate("game", "ActionRequest", request)
        except ContractError:
            return _reject(None, "INVALID_REQUEST")
        request_id = request["requestId"]
        action = request["action"]
        kind = action["type"]
        allowed_paths = {
            "inspect": {"action:inspect"},
            "present_evidence": {"action:present_evidence", "tool:present_evidence"},
        }
        if operation not in allowed_paths.get(kind, ()) or (
            kind == "present_evidence" and action["npcId"] not in self.visible_npcs
        ):
            return _reject(request_id, "INVALID_REQUEST")
        if request["sessionId"] != self.session_id:
            return _reject(request_id, "SESSION_MISMATCH")
        if actor_id != "investigator" or not self.may_invoke:
            return _reject(request_id, "FORBIDDEN")
        key = self._key(actor_id, request)
        prior = self._journal.get(key)
        if prior is not None:
            if (prior.operation, prior.request) != (operation, request):
                return _reject(request_id, "REQUEST_CONFLICT")
            if prior.finalized:
                # The terminal result is obtained via the read-only lookup.
                return _failure(request_id, "unknown")
            if prior.receipt is None:
                return _failure(request_id, "unknown")
            return deepcopy({**prior.receipt, "replayed": True})

        code = self._preconditions(request)
        if code is None and not_sent:
            return _failure(request_id, "not_sent")
        entry = RequestRecord(operation, deepcopy(request), now, worker=worker)
        self._journal[key] = entry
        if code is None and worker is not None:
            return _failure(request_id, "unknown")
        return self._record(entry, code)

    def _record(self, entry: RequestRecord, code: str | None) -> Record:
        request_id = entry.request["requestId"]
        if code is None:
            event_id = f"ev-{uuid4().hex[:12]}"
            self.applied_event_ids.append(event_id)
            self.state_version += 1
            receipt = {
                "status": "accepted",
                "requestId": request_id,
                "eventId": event_id,
                "replayed": False,
            }
        else:
            receipt = _reject(request_id, code)
        entry.worker = None
        entry.receipt = receipt
        return deepcopy(receipt)

    def complete(
        self, actor_id: str, request_id: str, *, now: float, worker: object
    ) -> Record | None:
        """Return None when that worker no longer owns an applicable request."""
        key = self.session_id, actor_id, request_id
        entry = self._journal.get(key)
        if entry is None or entry.worker is None or entry.worker is not worker:
            return None
        if now - entry.started >= RESPONDER_SECONDS:
            del self._journal[key]
            return _failure(request_id, "not_sent")
        return self._record(entry, self._preconditions(entry.request))

    def finalize_not_applied(self, actor_id: str, request_id: str, *, now: float) -> bool:
        """Model the developer-only terminal operation; result lookups remain read-only."""
        entry = self._journal.get((self.session_id, actor_id, request_id))
        if entry is None or entry.worker is None or now - entry.started < FINALIZE_AFTER_SECONDS:
            return False
        entry.finalized = True
        entry.worker = None
        return True

    def lookup(self, actor_id: str, call: Record, *, readable: bool = True) -> Record:
        try:
            self.contracts.validate("mcp", "Call", call)
            if call["name"] != "get_action_result":
                raise ContractError("INVALID_REQUEST", MESSAGES["INVALID_REQUEST"])
            request = call["arguments"]
            if request["sessionId"] != self.session_id:
                raise ContractError("SESSION_MISMATCH", MESSAGES["SESSION_MISMATCH"])
            if not self.may_lookup:
                raise ContractError("FORBIDDEN", MESSAGES["FORBIDDEN"])
            entry = self._journal.get(self._key(actor_id, request)) if readable else None
            if entry is None:
                value = {"status": "unconfirmed"}
            elif entry.finalized:
                value = {"status": "not_applied"}
            elif entry.receipt is None:
                value = {"status": "pending"}
            else:
                value = {"status": "found", "receipt": deepcopy(entry.receipt)}
            outcome = {"kind": "ok", "value": value}
        except ContractError as exc:
            outcome = {"kind": "error", "error": exc.payload}
        return self.contracts.mcp_result("get_action_result", outcome)
