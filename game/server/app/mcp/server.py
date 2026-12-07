"""게임 MCP 서버(#12, TodoList 3-8~3-12).

공식 MCP Python SDK의 stdio 서버로 게임 도구를 제공한다. 업무 규칙은 HTTP와 같은
`call_game_tool`(game_tools.py)·`GameSession`을 그대로 쓰고, 이 모듈은 전송 매핑만 맡는다.

- **도구 목록.** 공통 계약 `mcp.schema.json`의 `Call` 인자 스키마를 그대로 `inputSchema`로 낸다.
  NPC 행동 요청(#16)은 아직 등록하지 않는다.
- **NPC 도구(#82 초안).** `get_npc_memory`·`get_relationship`·`send_message`는 `create_server`에
  `NpcToolHandler`를 주입했을 때만 목록에 내고, 인증된 NPC 주체의 호출을 처리기에 넘긴다
  (npc_registration.py). 조사관은 `FORBIDDEN`이다. 게임 서버는 agent 패키지를 import하지 않는다.
  `python -m app.mcp.server` 실행에는 처리기가 없어 NPC 도구가 목록에 없다(#5·#14 공동 검토).
- **호출 주체.** 도구 인자가 아니라 전송 문맥에서 정한다. 서버를 띄울 때 `GAME_MCP_GRANTS`로
  `{토큰: {"sessionId", "role", "npcId"?}}`를 받고, 호출의 `_meta["agent-proj/game-grant"]` 토큰으로
  세션·역할을 찾는다. A의 #4 검증 서버와 같은 방식이며 실제 발급 절차는 1-20에서 공동 결정한다.
- **결과 매핑(계약 README).** 결과 값은 `structuredContent`에 싣는다. 도구 오류(`ToolError`)와
  규칙상 거절·실패(`status`가 `rejected`·`failed`)는 `isError: true`다. 알 수 없는 도구는 프로토콜
  오류(`INVALID_PARAMS`)로 처리한다.
- **저장.** 호출마다 SQLite에서 세션을 불러와 쓰기 잠금 안에서 처리하고 저장한다. HTTP 서버와 같은
  파일(`GAME_DB_PATH`)을 공유해도 서로의 갱신을 덮어쓰지 않는다.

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
from app.game.session import Responder, is_id
from app.game.store import SessionStore
from app.main import DEFAULT_DB_PATH
from app.mcp.game_tools import TOOL_ERROR_MESSAGES, Principal, call_game_tool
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
}
# 상태를 바꿀 수 있는 도구. 처리 뒤 세션을 저장한다.
WRITE_TOOLS = frozenset({"present_evidence", "add_investigation_record"})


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
    """계약 Result를 MCP 결과로 바꾼다. 업무 거절은 isError로 표시한다."""
    outcome = result["outcome"]
    if outcome["kind"] == "error":
        data, is_error = outcome["error"], True
    else:
        data = outcome["value"]
        is_error = data.get("status") in ("rejected", "failed")
    text = json.dumps(data, ensure_ascii=False)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)],
        structuredContent=data,
        isError=is_error,
    )


def _error_result(name: str, code: str) -> types.CallToolResult:
    return to_call_result(
        {
            "name": name,
            "outcome": {
                "kind": "error",
                "error": {"code": code, "message": TOOL_ERROR_MESSAGES[code]},
            },
        }
    )


def create_server(
    store: SessionStore,
    grants: dict[str, Grant],
    case: CaseDefinition | None = None,
    responder: Responder | None = None,
    npc_tool_handler: NpcToolHandler | None = None,
) -> Server:
    case = case or load_case("case-01")
    tools = contract_tools()
    if npc_tool_handler is not None:
        tools += npc_contract_tools(str(CONTRACT_SCHEMA.parent))
    names = {tool.name for tool in tools}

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
            result = call_game_tool(session, grant.principal, call, responder)
            value = result["outcome"].get("value", {})
            if params.name in WRITE_TOOLS and value.get("status") != "failed":
                store.save(session)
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
