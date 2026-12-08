"""게임 MCP 서버의 NPC 도구 등록 경계(#82, TodoList 3-21).

`get_npc_memory`·`get_relationship`·`send_message`는 A의 NPC 상태 모듈이 처리한다. 게임 서버는 도구
목록·호출 주체 확인·세션 잠금과 저장만 맡고, 실제 처리는 주입된 `NpcToolHandler`에 넘긴다.
게임 서버(game/server)가 agent 패키지를 직접 import할지는 #5·#14 공동 검토 사항이라 여기에는 직접
의존을 두지 않는다. 연결 예시와 통합 검사는 scripts/check_npc_tools_bridge.py에 있다.

- 처리기가 없거나 호출 주체가 조사관이면 `FORBIDDEN`이다. 사건에 없는 NPC 주체도 `FORBIDDEN`이다.
- 처리기는 계약 `VersionedResult`(`contractVersion`·`name`·`outcome`)를 돌려준다. 서버는 이름·버전·
  `outcome` 형태만 확인하고 그대로 `structuredContent`에 싣는다.
- 처리기는 같은 세션 잠금 안에서 불린다. `send_message`의 승인 이벤트·요청 기록은 처리기가
  `app.game.npc_share.request_share`로 세션에 남기고, 서버가 호출 뒤 세션을 저장한다.
"""

import json
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any
from urllib.parse import urldefrag, urljoin

from app.game.session import CONTRACT_VERSION, GameSession
from app.mcp.game_tools import Principal, tool_error
from mcp import types

NPC_TOOL_DESCRIPTIONS = {
    "get_npc_memory": "호출한 NPC 자신의 세션 기억 중 볼 수 있는 항목을 조회한다.",
    "get_relationship": "호출한 NPC가 대상 인물에게 갖는 관계 상태를 조회한다.",
    "send_message": "허용된 후보 정보를 다른 NPC에게 전달하도록 서버에 요청한다.",
}
NPC_TOOL_NAMES = frozenset(NPC_TOOL_DESCRIPTIONS)
# 상태를 바꿀 수 있는 NPC 도구. 처리 뒤 세션을 저장한다.
NPC_WRITE_TOOLS = frozenset({"send_message"})

# (인증된 NPC 주체, 잠금 안에서 불러온 세션, 계약 Call) → 계약 VersionedResult.
type NpcToolHandler = Callable[[Principal, GameSession, dict[str, Any]], dict[str, Any]]


def call_npc_tool(
    handler: NpcToolHandler | None,
    session: GameSession,
    principal: Principal,
    call: dict[str, Any],
) -> dict[str, Any]:
    """NPC 도구 호출을 처리기에 넘긴다. 처리기의 결과가 같은 도구의 VersionedResult인지 확인한다."""
    name = call["name"]
    if (
        handler is None
        or principal.role != "npc"
        or session.case.resident(principal.npc_id or "") is None
    ):
        return tool_error(name, "FORBIDDEN")
    result = handler(principal, session, call)
    if (
        not isinstance(result, dict)
        or result.get("contractVersion") != CONTRACT_VERSION
        or result.get("name") != name
        or not isinstance(result.get("outcome"), dict)
        or result["outcome"].get("kind") not in ("ok", "error")
    ):
        raise TypeError("NPC 도구 처리기가 계약 VersionedResult를 돌려주지 않았습니다.")
    return result


@cache
def npc_contract_tools(schema_dir: str) -> tuple[types.Tool, ...]:
    """계약 Call 스키마에서 NPC 도구 인자를 꺼내 다른 스키마 참조를 펼친 `inputSchema`로 낸다."""
    documents = {}
    for path in sorted(Path(schema_dir).glob("*.schema.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        documents[document["$id"]] = document
    mcp_schema = next(doc for doc in documents.values() if doc["$id"].endswith("/mcp.schema.json"))
    tools = []
    for option in mcp_schema["$defs"]["Call"]["oneOf"]:
        name = option["properties"]["name"]["const"]
        if name in NPC_TOOL_DESCRIPTIONS:
            tools.append(
                types.Tool(
                    name=name,
                    description=NPC_TOOL_DESCRIPTIONS[name],
                    inputSchema=_inline(
                        option["properties"]["arguments"], mcp_schema["$id"], documents
                    ),
                )
            )
    if {tool.name for tool in tools} != NPC_TOOL_NAMES:
        raise RuntimeError("공통 계약에 NPC 도구 정의가 없습니다.")
    return tuple(tools)


def _inline(node: Any, base: str, documents: dict[str, Any], depth: int = 0) -> Any:
    """`$ref`를 같은 계약 묶음 안의 정의로 바꾼다. 도구 인자에는 순환 참조가 없다."""
    if depth > 32:
        raise RuntimeError("계약 스키마 참조가 너무 깊습니다.")
    if isinstance(node, list):
        return [_inline(item, base, documents, depth) for item in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        url, fragment = urldefrag(urljoin(base, node["$ref"]))
        target: Any = documents[url]
        for part in filter(None, fragment.split("/")):
            target = target[part]
        siblings = {key: value for key, value in node.items() if key != "$ref"}
        resolved = _inline(target, url, documents, depth + 1)
        return {**resolved, **_inline(siblings, base, documents, depth)}
    return {key: _inline(value, base, documents, depth) for key, value in node.items()}
