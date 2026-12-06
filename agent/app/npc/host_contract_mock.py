"""NPC host test double for initialization and filtered cursor checkpoints."""

from copy import deepcopy

from .case_01 import CASE_ID
from .contracts import ContractError, Contracts, Record, can_read
from .state import NpcSession


class NpcHostContractMock:
    def __init__(self, case_version: str, audience: set[str], contracts: Contracts | None = None):
        self._contracts = contracts or Contracts()
        self._case_version = case_version
        self._audience = frozenset(audience)
        self._checkpoints: dict[str, Record] = {}

    def initialize(self, request: Record) -> Record:
        """Replay the initial acknowledgement even if the NPC state has since advanced."""
        try:
            self._contracts.validate("agent", "NpcInitializationRequest", request)
            if request["caseId"] != CASE_ID or request["caseVersion"] != self._case_version:
                raise ContractError("STALE_STATE", "현재 사건 버전으로 초기화해야 합니다.")
            session_id = request["sessionId"]
            if session_id not in self._checkpoints:
                session = NpcSession(session_id, self._case_version, contracts=self._contracts)
                self._checkpoints[session_id] = {"snapshot": session.snapshot(), "afterSequence": 0}
            response = {"status": "initialized", **request}
        except ContractError as exc:
            response = {"status": "rejected", "error": exc.payload}
        self._contracts.validate("agent", "NpcInitializationResponse", response)
        return response

    def confirms_initialization(self, request: Record, response: Record) -> bool:
        """Use only a positive, exactly matching acknowledgment as an activation condition."""
        self._contracts.validate("agent", "NpcInitializationRequest", request)
        self._contracts.validate("agent", "NpcInitializationResponse", response)
        return response == {"status": "initialized", **request}

    def checkpoint(self, session_id: str) -> Record:
        if session_id not in self._checkpoints:
            raise ContractError("SESSION_MISMATCH", "초기화된 NPC 세션이 필요합니다.")
        return deepcopy(self._checkpoints[session_id])

    def _visible(self, event: Record) -> bool:
        visibility = event["visibility"]
        if visibility["kind"] == "public":
            return True
        if event["type"] == "information_shared":
            return event["payload"]["recipientNpcId"] in self._audience
        return any(can_read(visibility, npc_id) for npc_id in self._audience)

    def cursor_page(self, session_id: str, request: Record, journal: list[Record]) -> Record:
        self._contracts.validate("game", "EventCursorRequest", request)
        after = request["afterSequence"]
        limit = request.get("limit", 50)
        latest = len(journal)
        if after > latest:
            raise ContractError("STALE_STATE", "저장된 처리 위치를 확인해 주세요.")
        events = []
        scanned = after
        for sequence, event in enumerate(journal[after:], start=after + 1):
            self._contracts.validate_host_event(event)
            if event["sessionId"] != session_id or event["sequence"] != sequence:
                raise ContractError(
                    "INVALID_REQUEST", "같은 세션의 순서가 있는 이벤트가 필요합니다."
                )
            scanned = sequence
            if self._visible(event):
                events.append(deepcopy(event))
                if len(events) == limit:
                    break
        page = {
            "events": events,
            "lastDeliveredSequence": events[-1]["sequence"] if events else None,
            "scannedThroughSequence": scanned,
            "hasMore": scanned < latest,
            "latestSequence": latest,
        }
        self._contracts.validate("game", "EventCursorPage", page)
        return page

    def consume_page(self, session_id: str, page: Record) -> Record:
        """Apply a page in memory and publish one checkpoint when all events succeed."""
        self._contracts.validate("game", "EventCursorPage", page)
        current = self.checkpoint(session_id)
        after = current["afterSequence"]
        scanned = page["scannedThroughSequence"]
        latest = page["latestSequence"]
        sequences = [event["sequence"] for event in page["events"]]
        if after > latest:
            raise ContractError("STALE_STATE", "저장된 처리 위치를 확인해 주세요.")
        if (
            not after <= scanned <= latest
            or sequences != sorted(set(sequences))
            or (sequences and sequences[-1] > scanned)
            or page["lastDeliveredSequence"] != (sequences[-1] if sequences else None)
            or page["hasMore"] != (scanned < latest)
        ):
            raise ContractError("INVALID_REQUEST", "이벤트와 처리 위치가 일치해야 합니다.")

        session = NpcSession.restore(
            current["snapshot"],
            session_id=session_id,
            case_version=self._case_version,
            contracts=self._contracts,
        )
        # At-least-once delivery can repeat an already applied event. Unseen events
        # behind the scan position cannot be accepted.
        seen = {entry["event"]["eventId"] for entry in current["snapshot"]["entries"]}
        for event in page["events"]:
            self._contracts.validate_host_event(event)
            if event["sessionId"] != session_id:
                raise ContractError("SESSION_MISMATCH", "현재 세션의 승인 이벤트가 필요합니다.")
            if not self._visible(event):
                raise ContractError("FORBIDDEN", "현재 권한으로 이 이벤트를 사용할 수 없습니다.")
            if event["sequence"] <= after and event["eventId"] not in seen:
                raise ContractError("STALE_STATE", "이미 검사한 위치의 새로운 이벤트입니다.")
            session.apply_game_event(event)
        self._checkpoints[session_id] = {"snapshot": session.snapshot(), "afterSequence": scanned}
        return self.checkpoint(session_id)
