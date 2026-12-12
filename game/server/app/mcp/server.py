"""게임 MCP 서버(#12, TodoList 3-8~3-12).

공식 MCP Python SDK의 stdio 서버로 게임 도구를 제공한다. 업무 규칙은 HTTP와 같은
`call_game_tool`(game_tools.py)·`GameSession`을 그대로 쓰고, 이 모듈은 전송 매핑만 맡는다.

- **도구 목록.** 공통 계약 `mcp.schema.json`의 `Call` 인자 스키마를 그대로 `inputSchema`로 낸다.
  NPC 행동 요청(`request_npc_action`)은 게임 규칙으로 처리한다(#82).
- **NPC 도구(#82).** `get_npc_memory`·`get_relationship`·`send_message`는 `create_server`에
  `NpcToolHandler`를 주입했을 때만 목록에 내고, 인증된 NPC 주체의 호출을 처리기에 넘긴다
  (npc_registration.py). 조사관은 `FORBIDDEN`이다. 게임 서버는 agent 패키지를 import하지 않는다.
  `python -m app.mcp.server` 실행에는 처리기가 없어 NPC 도구가 목록에 없다. 운영 진입점의 처리기 주입
  위치는 #82 댓글 4절에서 A와 정한다.
- **호출 주체.** 도구 인자가 아니라 전송 문맥에서 정한다. 서버를 띄울 때 `GAME_MCP_GRANTS`로
  `{토큰: {"sessionId", "role", "npcId"?}}`를 받고, 호출의 `_meta["agent-proj/game-grant"]` 토큰으로
  세션·역할을 찾는다. A의 #4 검증 서버와 같은 방식이며 실제 발급 절차는 1-20에서 공동 결정한다.
- **결과 매핑(#78 확정 계약).** `VersionedResult` 봉투 `{contractVersion, name, outcome}`를 그대로
  `structuredContent`에 싣고, 같은 JSON을 텍스트 내용으로도 넣는다. 도구 오류(`ToolError`)와
  규칙상 거절·실패(`status`가 `rejected`·`failed`)는 `isError: true`다. 알 수 없는 도구는 프로토콜
  오류(`INVALID_PARAMS`)로 처리한다.
- **저장.** 호출마다 SQLite에서 세션을 불러와 쓰기 잠금 안에서 처리하고 저장한다. HTTP 서버와 같은
  파일(`GAME_DB_PATH`)을 공유해도 서로의 갱신을 덮어쓰지 않는다.
- **면담 응답(서버·계약 차이 1-4).** `present_evidence`는 HTTP 면담과 같이 응답기를 쓰기 잠금 밖에서
  최대 `interview_timeout`(기본 #76 합의 5초) 기다린다(responder_call.py). 첫 검증은 문맥만 만들고
  저장하지 않으며, 적용 직전 최신 세션의 문맥이 처음과 다르면 `RESPONSE_UNAVAILABLE`(`not_sent`)이다.
  응답을 기다리는 동안 같은 파일의 다른 호출(조회·HTTP)은 막히지 않는다.

실행: `cd game/server && GAME_MCP_GRANTS='{"tok": {"sessionId": "...", "role": "investigator"}}'
uv run --locked python -m app.mcp.server`
"""

import asyncio
import json
import os
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from app.game.case_data import CaseDefinition, load_case
from app.game.mock_responder import mock_responder
from app.game.responder_call import (
    INTERVIEW_TIMEOUT_SECONDS,
    InterviewCapture,
    answer_for,
    ask_responder,
)
from app.game.session import GameSession, Responder, is_id
from app.game.store import SessionStore
from app.main import DEFAULT_DB_PATH
from app.mcp.game_tools import Principal, call_game_tool, tool_error
from app.mcp.npc_registration import (
    NPC_TOOL_NAMES,
    NPC_WRITE_TOOLS,
    NpcToolHandler,
    call_npc_tool,
    npc_contract_tools,
)
from mcp import MCPError, stdio_server, types
from mcp.server import Server, ServerRequestContext

SERVER_NAME = "muyeon-game"
GRANTS_ENV = "GAME_MCP_GRANTS"
GRANT_META_KEY = "agent-proj/game-grant"
CONTRACT_SCHEMA = (
    Path(__file__).resolve().parents[4]
    / "shared"
    / "contracts"
    / "npc"
    / "schemas"
    / "mcp.schema.json"
)
TOOL_DESCRIPTIONS = {
    "get_world_state": "현재 세션에서 호출 주체가 볼 수 있는 장소·시간·주민을 조회한다.",
    "get_accessible_evidence": "호출 주체가 확보했거나 공유가 승인된 증거만 조회한다.",
    "present_evidence": "조사관이 확보한 증거를 같은 장소의 주민에게 제시한다.",
    "get_investigation_records": "조사관의 공개 수첩(증거·진술·연결·모순·추론)을 조회한다.",
    "add_investigation_record": "조사관이 소유한 근거로 연결·모순·추론 기록을 수첩에 추가한다.",
    "get_action_result": "적용 여부를 모르는 자신의 MCP 요청 결과를 읽기 전용으로 조회한다.",
    "request_npc_action": "NPC가 자신의 주요 행동을 요청한다. 서버가 권한·조건을 검증해 반영한다.",
}
# 상태를 바꿀 수 있는 도구. 처리 뒤 세션을 저장한다.
WRITE_TOOLS = frozenset({"present_evidence", "add_investigation_record", "request_npc_action"})


@dataclass(frozen=True)
class Grant:
    session_id: str
    principal: Principal


class GrantError(ValueError):
    pass


def parse_grants(raw: str) -> dict[str, Grant]:
    """`GAME_MCP_GRANTS` JSON을 검증한다. 역할은 investigator 또는 npc(npcId 필수)다."""
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise GrantError("JSON 형식이 아닙니다.") from exc
    if not isinstance(data, dict) or not data:
        raise GrantError("토큰이 하나 이상 필요합니다.")
    grants = {}
    for token, scope in data.items():
        if not isinstance(token, str) or len(token) < 8:
            raise GrantError("토큰은 8자 이상의 문자열이어야 합니다.")
        if not isinstance(scope, dict) or not is_id(scope.get("sessionId")):
            raise GrantError(f"{token[:4]}…: sessionId가 올바르지 않습니다.")
        if scope.get("role") == "investigator" and set(scope) == {"sessionId", "role"}:
            principal = Principal.investigator()
        elif (
            scope.get("role") == "npc"
            and set(scope) == {"sessionId", "role", "npcId"}
            and is_id(scope["npcId"])
        ):
            principal = Principal.npc(scope["npcId"])
        else:
            raise GrantError(f"{token[:4]}…: 역할은 investigator 또는 npc(npcId)입니다.")
        grants[token] = Grant(scope["sessionId"], principal)
    return grants


@cache
def contract_tools() -> tuple[types.Tool, ...]:
    """계약 Call 스키마에서 이 서버가 처리하는 도구의 인자 스키마를 꺼낸다."""
    schema = json.loads(CONTRACT_SCHEMA.read_text(encoding="utf-8"))
    tools = []
    for option in schema["$defs"]["Call"]["oneOf"]:
        name = option["properties"]["name"]["const"]
        if name in TOOL_DESCRIPTIONS:
            tools.append(
                types.Tool(
                    name=name,
                    description=TOOL_DESCRIPTIONS[name],
                    inputSchema=option["properties"]["arguments"],
                )
            )
    if {tool.name for tool in tools} != set(TOOL_DESCRIPTIONS):
        raise RuntimeError("공통 계약에 게임 도구 정의가 없습니다.")
    return tuple(tools)


def to_call_result(result: dict[str, Any]) -> types.CallToolResult:
    """계약 VersionedResult 봉투를 MCP 결과로 바꾼다. 업무 거절은 isError로 표시한다."""
    outcome = result["outcome"]
    is_error = outcome["kind"] == "error" or outcome["value"].get("status") in (
        "rejected",
        "failed",
    )
    text = json.dumps(result, ensure_ascii=False)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)],
        structuredContent=result,
        isError=is_error,
    )


def _error_result(name: str, code: str) -> types.CallToolResult:
    return to_call_result(tool_error(name, code))


def _save_unless_failed(
    store: SessionStore, session: GameSession, name: str, result: dict[str, Any]
) -> None:
    """쓰기 도구의 결과가 상태를 바꾸지 않는 실패(`failed`)가 아니면 세션을 저장한다."""
    value = result["outcome"].get("value", {})
    if name in WRITE_TOOLS and value.get("status") != "failed":
        store.save(session)


def create_server(
    store: SessionStore,
    grants: dict[str, Grant],
    case: CaseDefinition | None = None,
    responder: Responder | None = None,
    npc_tool_handler: NpcToolHandler | None = None,
    *,
    require_npc_tools: bool = False,
    interview_timeout: float = INTERVIEW_TIMEOUT_SECONDS,
) -> Server:
    """게임 MCP 서버를 만든다.

    처리기 없이 띄우는 개발용 실행은 NPC 도구를 목록에 내지 않는다. 정상 게임 실행은
    `require_npc_tools=True`로 띄워 NPC 도구 처리기가 없으면 서버를 만들지 않는다(#82 합의 7).
    처리기가 있으면 필수 NPC 도구 세 개를 모두 등록하며, 계약에 정의가 빠졌으면
    `npc_contract_tools`가 실패한다.
    """
    case = case or load_case("case-01")
    tools = contract_tools()
    if npc_tool_handler is not None:
        tools += npc_contract_tools(str(CONTRACT_SCHEMA.parent))
    names = {tool.name for tool in tools}
    if require_npc_tools and npc_tool_handler is None:
        raise ValueError("정상 게임 실행에는 NPC 도구 처리기(npc_tool_handler)가 필요합니다.")

    async def list_tools(
        ctx: ServerRequestContext, params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        return types.ListToolsResult(tools=list(tools))

    async def call_tool(
        ctx: ServerRequestContext, params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        if params.name not in names:
            raise MCPError(types.INVALID_PARAMS, "unknown_tool")
        token = (params.meta or {}).get(GRANT_META_KEY)
        grant = grants.get(token) if isinstance(token, str) else None
        if grant is None:
            return _error_result(params.name, "FORBIDDEN")
        call = {"name": params.name, "arguments": params.arguments or {}}
        with store.exclusive():
            session = store.load(case, grant.session_id)
            if session is None:
                return _error_result(params.name, "SESSION_MISMATCH")
            if params.name in NPC_TOOL_NAMES:
                result = call_npc_tool(npc_tool_handler, session, grant.principal, call)
                # 처리기가 결과를 확인하지 못해도(application unknown) 요청 기록은 세션에 남긴다.
                if params.name in NPC_WRITE_TOOLS:
                    store.save(session)
                return to_call_result(result)
            # 첫 검증에서는 면담 문맥만 받아 두고 응답하지 않는다. 이 세션 객체는 저장하지 않는다.
            capture = InterviewCapture()
            result = call_game_tool(
                session, grant.principal, call, capture if responder is not None else None
            )
            asked = capture.asked
            if asked is None:
                _save_unless_failed(store, session, params.name, result)
                return to_call_result(result)
        reply = await ask_responder(responder, asked, interview_timeout)
        with store.exclusive():
            session = store.load(case, grant.session_id)
            if session is None:
                return _error_result(params.name, "SESSION_MISMATCH")
            result = call_game_tool(session, grant.principal, call, answer_for(asked, reply))
            _save_unless_failed(store, session, params.name, result)
        return to_call_result(result)

    return Server(SERVER_NAME, version="0.1.0", on_list_tools=list_tools, on_call_tool=call_tool)


async def serve() -> None:
    try:
        grants = parse_grants(os.environ[GRANTS_ENV])
    except KeyError:
        raise SystemExit(f"{GRANTS_ENV}가 필요합니다.") from None
    except GrantError as exc:
        raise SystemExit(f"{GRANTS_ENV}: {exc}") from None
    store = SessionStore(os.environ.get("GAME_DB_PATH", DEFAULT_DB_PATH))
    responder = mock_responder if os.environ.get("GAME_MOCK_RESPONDER") == "1" else None
    server = create_server(store, grants, responder=responder)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(serve())
