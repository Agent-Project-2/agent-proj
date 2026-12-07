"""#82 A의 실제 NpcTools를 게임 MCP 서버의 NPC 도구 처리기에 붙여 보는 통합 검사(초안).

게임 서버(game/server)는 agent 패키지를 import하지 않는다(#5·#14 공동 검토 전). 그래서 연결 예시와
검사를 저장소 공용 위치인 scripts/에 두고, 두 패키지를 함께 경로에 올려 실행한다. 게임 서버 개발
환경에 A의 NPC 상태 모듈이 쓰는 jsonschema·referencing·mcp가 모두 있어 그 환경을 쓴다.

    cd game/server && uv run --locked python ../../scripts/check_npc_tools_bridge.py

확인하는 것(공식 MCP SDK 클라이언트로 서버에 같은 프로세스에서 접속):
1. 처리기를 주입한 서버의 도구 목록에 NPC 도구 세 개가 계약 인자 스키마로 있다.
2. 조사관 grant의 NPC 도구 호출은 FORBIDDEN이고, NPC grant의 기억·관계 조회는 A의 상태 모듈 값이다.
3. 기본 실행 조건(같은 장소)에서는 case-01의 하린→재현 전달이 NOT_HERE로 거절된다.
4. 실행 조건을 계약 예시처럼 허용하면 승인 이벤트가 세션에 남고, 호스트가 승인 이벤트를
   `apply_approved_share`로 전달해 재현의 기억에 들어간다. 재시도는 replayed, 다른 입력은 충돌이다.
5. 승인 이벤트·요청 기록은 SQLite 저장본에 남고 조사관 공개 상태에는 드러나지 않는다.

이 검사의 발췌(E04 시각 모순)는 계약 예시 값이다. 실제 발췌 공급(#73)과 NPC 상태 저장(2-11)은 미정이다.
"""

import asyncio
import json
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "game" / "server"), str(ROOT)]

from app.game.case_data import load_case  # noqa: E402
from app.game.npc_share import (  # noqa: E402
    FragmentSource,
    Reachable,
    no_fragments,
    npc_events,
    npc_events_after,
    request_share,
    same_location,
    share_candidates,
)
from app.game.session import GameSession  # noqa: E402
from app.game.store import SessionStore  # noqa: E402
from app.mcp.game_tools import Principal  # noqa: E402
from app.mcp.server import GRANT_META_KEY, Grant, create_server  # noqa: E402
from mcp import Client  # noqa: E402

from agent.app.mcp.npc_tools import NpcTools  # noqa: E402
from agent.app.npc.contracts import NpcPrincipal  # noqa: E402
from agent.app.npc.state import NpcSession  # noqa: E402

SESSION_ID = "bridge-session"
EXAMPLE = json.loads(
    (ROOT / "shared/contracts/npc/examples/case-01-npc.json").read_text(encoding="utf-8")
)
CANDIDATE = EXAMPLE["expectedShare"]["arguments"]["candidate"]
SUMMARY = EXAMPLE["approvedEvent"]["payload"]["summary"]
CAUSE = "ev-1"  # 도착 이벤트. 실제 원인 이벤트 선택은 #16 판단 흐름에서 정한다.


def example_fragments(session: GameSession, sender: str, cause_id: str) -> list[dict[str, Any]]:
    """계약 예시의 발췌 하나만 하린에게 허용한다. TODO(#73): 사건 원본 발췌로 교체."""
    if sender == "harin" and cause_id == CAUSE:
        return [{"candidate": dict(CANDIDATE), "summary": SUMMARY}]
    return []


@dataclass
class NpcToolsBridge:
    """게임 세션마다 A의 NpcSession을 두고, 호출마다 그 세션에 묶인 호스트 함수로 NpcTools를 만든다.

    NPC 상태는 메모리에만 있다. 게임 저장본과 함께 저장·복원하는 방법은 서버·계약 차이 2-11이다.
    """

    fragments: FragmentSource = no_fragments
    reachable: Reachable = same_location
    states: dict[str, NpcSession] = field(default_factory=dict)
    cursors: dict[str, int] = field(default_factory=dict)

    def __call__(
        self, principal: Principal, session: GameSession, call: dict[str, Any]
    ) -> dict[str, Any]:
        state = self.states.get(session.session_id)
        if state is None:
            state = self.states[session.session_id] = NpcSession(
                session.session_id, session.case.case_version
            )
        npc = NpcPrincipal(session.session_id, principal.npc_id)

        def candidates(caller: NpcPrincipal, cause_id: str) -> list[dict[str, Any]]:
            if caller != npc:
                return []
            return share_candidates(session, caller.npc_id, cause_id, self.fragments)

        def share(caller: NpcPrincipal, arguments: dict[str, Any], may_share) -> dict[str, Any]:
            if caller != npc:
                raise PermissionError("인증된 NPC와 다른 주체입니다.")
            return request_share(
                session,
                caller.npc_id,
                arguments,
                may_share,
                fragments=self.fragments,
                reachable=self.reachable,
            )

        tools = NpcTools(state, share_candidates=candidates, request_share=share)
        self._deliver(session, tools)
        result = tools.call_npc_tool(npc, call)
        self._deliver(session, tools)
        return result

    def _deliver(self, session: GameSession, tools: NpcTools) -> None:
        """승인 이벤트를 세션 순서대로 A의 상태에 전달한다. 관계 신호는 아직 넘기지 않는다."""
        cursor = self.cursors.get(session.session_id, 0)
        for event in npc_events_after(session, cursor):
            tools.apply_approved_share(event)
            self.cursors[session.session_id] = event["sequence"]


async def scenario(store: SessionStore, case, bridge: NpcToolsBridge) -> dict[str, Any]:
    grants = {
        "tok-investigator": Grant(SESSION_ID, Principal.investigator()),
        "tok-npc-harin": Grant(SESSION_ID, Principal.npc("harin")),
        "tok-npc-jaehyeon": Grant(SESSION_ID, Principal.npc("jaehyeon")),
    }
    server = create_server(store, grants, case=case, npc_tool_handler=bridge)
    send = {
        "sessionId": SESSION_ID,
        "requestId": "r-share-1",
        "causationEventId": CAUSE,
        "candidate": CANDIDATE,
    }
    async with Client(server) as client:

        async def call(name, arguments, token):
            result = await client.call_tool(name, arguments, meta={GRANT_META_KEY: token})
            return result.is_error, result.structured_content

        tools = {tool.name for tool in (await client.list_tools()).tools}
        return {
            "tools": tools,
            "investigator": await call(
                "get_npc_memory", {"sessionId": SESSION_ID, "npcId": "harin"}, "tok-investigator"
            ),
            "harinMemory": await call(
                "get_npc_memory", {"sessionId": SESSION_ID, "npcId": "harin"}, "tok-npc-harin"
            ),
            "relationship": await call(
                "get_relationship",
                {"sessionId": SESSION_ID, "targetActorId": "jaehyeon"},
                "tok-npc-harin",
            ),
            "send": await call("send_message", send, "tok-npc-harin"),
            "replay": await call("send_message", send, "tok-npc-harin"),
            "conflict": await call(
                "send_message", {**send, "expectedStateVersion": 0}, "tok-npc-harin"
            ),
            "jaehyeonMemory": await call(
                "get_npc_memory",
                {"sessionId": SESSION_ID, "npcId": "jaehyeon"},
                "tok-npc-jaehyeon",
            ),
        }


def run(bridge: NpcToolsBridge, directory: Path):
    case = load_case("case-01")
    store = SessionStore(directory / "game.sqlite3")
    try:
        store.save(GameSession.new(case, SESSION_ID))
        result = asyncio.run(scenario(store, case, bridge))
        return result, store.load(case, SESSION_ID)
    finally:
        store.close()


def check(condition: bool, label: str) -> None:
    print(("ok   " if condition else "FAIL ") + label)
    if not condition:
        raise SystemExit(1)


def received(memory_result, event_id: str) -> list[dict[str, Any]]:
    return [row for row in memory_result[1]["memories"] if row.get("receivedEventId") == event_id]


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        strict, strict_saved = run(
            NpcToolsBridge(fragments=example_fragments), Path(tmp) / "strict"
        )
        open_, saved = run(
            NpcToolsBridge(fragments=example_fragments, reachable=lambda *_: True),
            Path(tmp) / "open",
        )

    check({"get_npc_memory", "get_relationship", "send_message"} <= strict["tools"], "도구 목록")
    check(
        strict["investigator"] == (True, strict["investigator"][1])
        and strict["investigator"][1]["code"] == "FORBIDDEN",
        "조사관의 NPC 도구 호출은 FORBIDDEN",
    )
    check(
        strict["harinMemory"][0] is False and bool(strict["harinMemory"][1]["memories"]),
        "하린 기억 조회(A 상태 모듈)",
    )
    check(
        strict["relationship"][0] is False and "relationship" in strict["relationship"][1],
        "하린→재현 관계 조회",
    )
    check(
        strict["send"][1]["status"] == "rejected"
        and strict["send"][1]["error"]["code"] == "NOT_HERE"
        and npc_events(strict_saved) == [],
        "기본 실행 조건(같은 장소)에서 case-01 전달은 NOT_HERE",
    )
    check(
        open_["send"] == (False, {**open_["send"][1], "status": "accepted", "replayed": False}),
        "허용 조건에서 전달 승인",
    )
    check(open_["replay"][1].get("replayed") is True, "같은 요청 재시도는 replayed")
    check(open_["conflict"][1]["error"]["code"] == "REQUEST_CONFLICT", "같은 ID 다른 입력은 충돌")
    rows = received(open_["jaehyeonMemory"], open_["send"][1]["eventId"])
    check(
        len(rows) == 1
        and rows[0]["kind"] == "transmitted"
        and rows[0]["summary"] == SUMMARY
        and rows[0]["sourceActorId"] == "harin",
        "승인 이벤트가 재현의 전달 기억으로 한 번 반영",
    )
    events = npc_events(saved)
    check(
        [event["eventId"] for event in events] == [open_["send"][1]["eventId"]]
        and all(event["eventId"] != "ev-share-1" for event in saved.public_state()["events"]),
        "승인 이벤트는 저장본에 남고 공개 상태에는 없음",
    )
    print("NPC 도구 연결 통합 검사 통과")


if __name__ == "__main__":
    main()
