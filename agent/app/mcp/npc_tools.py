"""Transport-independent NPC tool handlers for the game MCP host."""

from collections.abc import Callable, Sequence
from copy import deepcopy

from ..npc.contracts import ContractError, Contracts, NpcPrincipal, Record
from ..npc.relationships import VerifiedRelationshipSignal
from ..npc.state import NpcSession

NPC_TOOL_NAMES = frozenset({"get_npc_memory", "get_relationship", "send_message"})

type ShareCandidates = Callable[[NpcPrincipal, str], Sequence[Record]]
type RequestShare = Callable[[NpcPrincipal, Record, Callable[[], bool]], Record]

_TOOL_ERRORS = {
    "INVALID_REQUEST": "공통 계약에 맞는 입력이 필요합니다.",
    "SESSION_MISMATCH": "현재 조사 세션에서 다시 시도해 주세요.",
    "FORBIDDEN": "이 NPC 도구 요청을 수행할 권한이 없습니다.",
}


class NpcTools:
    """Bind one NPC state instance to a trusted host's candidate and approval functions."""

    def __init__(
        self,
        session: NpcSession,
        *,
        share_candidates: ShareCandidates,
        request_share: RequestShare,
        contracts: Contracts | None = None,
    ) -> None:
        self._session = session
        self._share_candidates = share_candidates
        self._request_share = request_share
        self._contracts = contracts or Contracts()

    def call_npc_tool(self, principal: NpcPrincipal | None, call: Record) -> Record:
        """Return the current shared Result envelope. None represents a non-NPC caller."""
        name = call.get("name") if isinstance(call, dict) else None
        if not isinstance(name, str) or name not in NPC_TOOL_NAMES:
            raise ContractError("INVALID_REQUEST", "지원되는 NPC 도구가 필요합니다.")
        try:
            self._contracts.validate("mcp", "Call", call)
            args = call["arguments"]
            if "expectedStateVersion" in args and type(args["expectedStateVersion"]) is not int:
                raise ContractError("INVALID_REQUEST", _TOOL_ERRORS["INVALID_REQUEST"])
            if not isinstance(principal, NpcPrincipal):
                raise ContractError("FORBIDDEN", _TOOL_ERRORS["FORBIDDEN"])
            session_id = args["sessionId"]
            if name == "get_npc_memory":
                value = {
                    "memories": self._session.query_memories(
                        principal, session_id=session_id, npc_id=args["npcId"]
                    )
                }
            elif name == "get_relationship":
                value = {
                    "relationship": self._session.get_relationship(
                        principal,
                        session_id=session_id,
                        npc_id=principal.npc_id,
                        target_actor_id=args["targetActorId"],
                    )
                }
            else:
                self._session.require_owner(principal, session_id, principal.npc_id)
                value = self._send_message(principal, args)
            outcome = {"kind": "ok", "value": value}
        except ContractError as exc:
            outcome = {
                "kind": "error",
                "error": {"code": exc.code, "message": _TOOL_ERRORS[exc.code]},
            }
        result = {"name": name, "outcome": outcome}
        self._contracts.validate("mcp", "Result", result)
        return result

    def _send_message(self, principal: NpcPrincipal, args: Record) -> Record:
        request_id = args["requestId"]
        candidate = deepcopy(args["candidate"])
        cause_id = args["causationEventId"]

        def may_share() -> bool:
            allowed = self._share_candidates(principal, cause_id)
            if candidate not in allowed:
                return False
            try:
                return bool(
                    self._session.eligible_share_candidates(
                        principal, principal.session_id, [candidate]
                    )
                )
            except ContractError as exc:
                if exc.code != "FORBIDDEN":
                    raise
                return False

        # The host checks its request ledger before invoking may_share for a fresh request.
        # Replays use the recorded receipt even if the candidate has since been consumed.
        try:
            receipt = self._request_share(principal, deepcopy(args), may_share)
            self._contracts.validate("mcp", "WriteReceipt", receipt)
            if receipt["requestId"] != request_id:
                raise ContractError("RESPONSE_UNAVAILABLE", "요청 결과의 ID가 일치하지 않습니다.")
        except (ContractError, OSError):
            # The write may already have reached the game server. Never infer not_sent.
            return {
                "status": "failed",
                "requestId": request_id,
                "error": {
                    "code": "RESPONSE_UNAVAILABLE",
                    "message": "서버의 적용 결과를 확인할 수 없습니다.",
                },
                "application": "unknown",
            }
        if receipt["status"] == "accepted":
            return deepcopy(receipt)
        return {
            **receipt,
            "error": {
                "code": receipt["error"]["code"],
                "message": "서버가 NPC 정보 전달 요청을 완료하지 못했습니다.",
            },
        }

    def apply_approved_share(
        self,
        event: Record,
        *,
        relationship_signals: Sequence[VerifiedRelationshipSignal] = (),
    ) -> bool:
        """Host-only delivery of an already recorded game event, never a tool call."""
        self._contracts.validate("game", "SharedInformationEvent", event)
        return self._session.apply_game_event(event, relationship_signals=relationship_signals)
