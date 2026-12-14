"""#5 게임 MCP 도구의 계약 Mock(TodoList 1-19).

MCP 전송 없이 같은 프로세스에서 계약 `mcp#/$defs/Call`을 받아 `VersionedResult` 봉투
`{contractVersion, name, outcome}`을 돌려준다(#78 확정 계약). MCP 서버는 이 봉투를 그대로
`structuredContent`에 싣는다.
실제 게임 세션(GameSession)의 규칙을 그대로 쓰며, 실제 MCP 서버 등록·전송은 #12·#14 범위다.

- 호출 주체(Principal)는 도구 인자가 아니라 인증된 전송 문맥에서 정한다.
- 권한·세션·형식 오류는 `ToolError`로, 게임 규칙상 거절은 HTTP와 같은 `ActionResult`로 돌려준다.
- NPC는 규칙 일정에 따른 자기 위치만 본다. 증거 공유 승인(#14·#16) 전에는 증거 목록이 비어 있다.
- 상태를 바꾸는 도구는 `present_evidence`·`add_investigation_record`다. 호출한 쪽이 세션을 저장한다.
- `get_action_result`(#61 3-3)는 호출 주체 자신의 MCP 요청 기록만 읽는다. 기록이 있으면 `found`와
  `WriteReceipt`, 없으면 `unconfirmed`다. 처리 중 기록(`pending`)과 미적용 종결(`not_applied`)은
  #10 응답기 연결 때 생기므로 아직 돌려주지 않는다. HTTP로 보낸 요청이나 경로가 없는 기록은
  처음 요청한 경로에서 결과를 확인하도록 `REQUEST_CONFLICT`로 거절한다(#61 2절).
  `unconfirmed`를 받은 호출 측은 자동 재전송이나 새 ID 제출 없이 같은 ID로 결과를 계속 확인한다
  (#78 확정 계약, `shared/contracts/npc/confirmed-contract.md`).
- 수첩 도구(#6)는 조사관 전용이다. NPC의 수첩 접근은 계약에 없다.
- `request_npc_action`(#82 TodoList 3-23)은 NPC 전용이다. 인자 검증·실행은 `GameSession.request_npc_action`이
  맡고 결과는 `WriteReceipt`다. 지금은 이동만 실행하고 나머지 행동은 `UNAVAILABLE`로 거절한다.
"""

from dataclasses import dataclass
from typing import Any

from app.game.session import (
    CONTRACT_VERSION,
    ERROR_MESSAGES,
    INVESTIGATOR,
    GameSession,
    RecordRequestError,
    Responder,
    is_id,
)

TOOL_ARGUMENTS = {
    "get_world_state": ({"sessionId"}, set()),
    "get_accessible_evidence": ({"sessionId"}, {"evidenceId"}),
    "present_evidence": ({"sessionId", "requestId", "npcId", "evidenceId"}, set()),
    "get_investigation_records": ({"sessionId"}, set()),
    "get_action_result": ({"sessionId", "requestId"}, set()),
}
TOOL_OPERATION_PREFIX = "tool:"
# 인자 검증을 GameSession이 맡는 도구. 기록 본문·행동 객체는 ID가 아닌 값을 담는다.
SESSION_VALIDATED_TOOLS = frozenset({"add_investigation_record", "request_npc_action"})
# 공통 계약에 있지만 이 Mock이 다루지 않는 도구. NPC 도구(#14)·NPC 행동 요청(#16) 범위다.
OTHER_CONTRACT_TOOLS = frozenset(
    {
        "get_npc_memory",
        "get_relationship",
        "send_message",
    }
)
INVESTIGATOR_ONLY = frozenset(
    {"present_evidence", "get_investigation_records", "add_investigation_record"}
)
NPC_ONLY = frozenset({"request_npc_action"})
TOOL_ERROR_MESSAGES = {
    **ERROR_MESSAGES,
    "FORBIDDEN": "이 도구를 사용할 권한이 없습니다.",
    "EVIDENCE_NOT_ACQUIRED": "이 수사에서 확보한 증거만 볼 수 있습니다.",
}


@dataclass(frozen=True)
class Principal:
    """전송 문맥에서 인증된 호출 주체. role은 investigator 또는 npc다."""

    role: str
    npc_id: str | None = None

    @classmethod
    def investigator(cls) -> "Principal":
        return cls("investigator")

    @classmethod
    def npc(cls, npc_id: str) -> "Principal":
        return cls("npc", npc_id)


class ToolCallError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _arguments(name: str, call: Any) -> dict[str, str]:
    arguments = call.get("arguments")
    required, optional = TOOL_ARGUMENTS[name]
    if (
        set(call) != {"name", "arguments"}
        or not isinstance(arguments, dict)
        or not required <= set(arguments) <= required | optional
        or not all(is_id(value) for value in arguments.values())
    ):
        raise ToolCallError("INVALID_REQUEST")
    return arguments


def _world_state(session: GameSession, principal: Principal) -> dict[str, Any]:
    if principal.role == "npc":
        location_id = session.npc_location(str(principal.npc_id))
    else:
        location_id = session.location_id
    placements = session.resident_placements()
    return {
        "caseId": session.case.case_id,
        "locationId": location_id,
        "locationName": session.case.place(location_id)["name"],
        "gameMinute": session.game_minute,
        "residentIds": [
            npc_id
            for npc_id, placement in placements.items()
            if placement["locationId"] == location_id
            and (principal.role == "investigator" or npc_id == principal.npc_id)
        ],
        "stateVersion": session.state_version,
    }


def _accessible_evidence(
    session: GameSession, principal: Principal, evidence_id: str | None
) -> dict[str, Any]:
    # NPC는 제시받은 자료와 자기 보유 자료만 본다(#14 A 답변 1번 안, 서버·계약 차이 2-4).
    if principal.role == "investigator":
        views = session.evidence_views()
    else:
        views = session.npc_evidence_views(str(principal.npc_id))
    if evidence_id is None:
        return {"evidence": views}
    matched = [item for item in views if item["id"] == evidence_id]
    if not matched:
        # 존재하지 않는 ID와 아직 볼 수 없는 ID를 구분하지 않는다.
        raise ToolCallError("EVIDENCE_NOT_ACQUIRED")
    return {"evidence": matched}


def _actor(principal: Principal) -> str:
    """요청 기록의 행동 주체 ID. 조사관은 `investigator`, NPC는 자기 NPC ID다."""
    return INVESTIGATOR if principal.role == "investigator" else str(principal.npc_id)


def _action_result(session: GameSession, principal: Principal, request_id: str) -> dict[str, Any]:
    """계약 ReceiptLookup. 조회는 상태를 바꾸지 않는다."""
    prior = session.receipt(_actor(principal), request_id)
    if prior is None:
        # 같은 SQLite를 쓰는 다른 프로세스에서 아직 처리 중일 수 있어 미적용을 확정하지 않는다.
        return {"status": "unconfirmed"}
    operation = prior["operation"]
    if not isinstance(operation, str) or not operation.startswith(TOOL_OPERATION_PREFIX):
        raise ToolCallError("REQUEST_CONFLICT")
    result = prior["result"]
    if result["status"] == "accepted":
        receipt = {
            "status": "accepted",
            "requestId": request_id,
            "eventId": result["eventId"],
            "replayed": True,
        }
    else:
        receipt = {"status": "rejected", "requestId": request_id, "error": result["error"]}
    return {"status": "found", "receipt": receipt}


def call_game_tool(
    session: GameSession,
    principal: Principal,
    call: Any,
    responder: Responder | None = None,
) -> dict[str, Any]:
    """계약 Call 하나를 처리해 계약 VersionedResult를 돌려준다. 예외를 밖으로 던지지 않는다."""
    name = call.get("name") if isinstance(call, dict) else None
    if not isinstance(name, str) or name not in TOOL_ARGUMENTS.keys() | SESSION_VALIDATED_TOOLS:
        if isinstance(name, str) and name in OTHER_CONTRACT_TOOLS:
            return tool_error(name, "FORBIDDEN")
        # 계약에 없는 이름은 계약 Result로 표현할 수 없다. MCP 서버의 도구 목록 단계에서 막힌다.
        return tool_error(str(name), "INVALID_REQUEST")
    try:
        if principal.role == "npc":
            if session.case.resident(principal.npc_id or "") is None:
                raise ToolCallError("FORBIDDEN")
        elif principal.role != "investigator":
            raise ToolCallError("FORBIDDEN")
        if name in INVESTIGATOR_ONLY and principal.role != "investigator":
            raise ToolCallError("FORBIDDEN")
        if name in NPC_ONLY and principal.role != "npc":
            raise ToolCallError("FORBIDDEN")
        if name in SESSION_VALIDATED_TOOLS:
            if set(call) != {"name", "arguments"}:
                raise ToolCallError("INVALID_REQUEST")
            try:
                if name == "add_investigation_record":
                    value = session.add_record(call["arguments"], operation=f"tool:{name}")
                else:
                    value = session.request_npc_action(
                        str(principal.npc_id), call["arguments"], operation=f"tool:{name}"
                    )
            except RecordRequestError as exc:
                raise ToolCallError(exc.code) from exc
            return _ok(name, value)
        arguments = _arguments(name, call)
        if arguments["sessionId"] != session.session_id:
            raise ToolCallError("SESSION_MISMATCH")

        if name == "get_world_state":
            value = _world_state(session, principal)
        elif name == "get_accessible_evidence":
            value = _accessible_evidence(session, principal, arguments.get("evidenceId"))
        elif name == "get_investigation_records":
            value = {"records": session.notebook_records()}
        elif name == "get_action_result":
            value = _action_result(session, principal, arguments["requestId"])
        else:
            request = {
                "sessionId": arguments["sessionId"],
                "requestId": arguments["requestId"],
                "action": {
                    "type": "present_evidence",
                    "npcId": arguments["npcId"],
                    "evidenceId": arguments["evidenceId"],
                },
            }
            value = session.act(request, responder, operation=f"tool:{name}")
    except ToolCallError as exc:
        return tool_error(name, exc.code)
    return _ok(name, value)


def _ok(name: str, value: dict[str, Any]) -> dict[str, Any]:
    return {
        "contractVersion": CONTRACT_VERSION,
        "name": name,
        "outcome": {"kind": "ok", "value": value},
    }


def tool_error(name: str, code: str) -> dict[str, Any]:
    """도구 오류 봉투. MCP 서버의 전송 단계 거절(토큰·세션 확인)도 같은 형식을 쓴다."""
    return {
        "contractVersion": CONTRACT_VERSION,
        "name": name,
        "outcome": {"kind": "error", "error": {"code": code, "message": TOOL_ERROR_MESSAGES[code]}},
    }
