"""#82 A의 실제 NpcTools를 게임 MCP 서버의 NPC 도구 처리기에 붙여 보는 통합 검사.

게임 서버(game/server)는 agent 패키지를 import하지 않는다(운영 연결 위치는 #82 댓글 4절에서 A와 결정).
그래서 연결 예시와 검사를 저장소 공용 위치인 scripts/에 두고, 두 패키지를 함께 경로에 올려 실행한다.
게임 서버 개발 환경에 A의 NPC 상태 모듈이 쓰는 jsonschema·referencing·mcp가 모두 있어 그 환경을 쓴다.

    cd game/server && uv run --locked python ../../scripts/check_npc_tools_bridge.py

확인하는 것(공식 MCP SDK 클라이언트로 같은 프로세스의 서버에 접속, 외부 LLM 호출 없음):
1. 처리기를 주입한 서버의 도구 목록에 NPC 도구 세 개가 계약 인자 스키마로 있다.
2. 조사관 grant의 NPC 도구 호출은 FORBIDDEN이고, NPC grant의 기억·관계 조회는 A의 상태 모듈 값이다.
3. 기본 실행 조건(같은 장소)에서 떨어져 있는 해원→선우 전달은 NOT_HERE로 거절된다.
4. 선우가 `request_npc_action`의 `move`로 카페에 오면 같은 전달이 승인되고, 호스트가 서버 이벤트
   (`information_shared`)를 `apply_approved_share`로 전달해 선우의 기억에 한 번 들어간다.
   재시도는 replayed, 같은 ID 다른 입력은 REQUEST_CONFLICT다.
5. 승인 이벤트는 SQLite 저장본의 서버 이벤트에 남고 조사관 공개 상태·이벤트 조회에는 드러나지 않는다.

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
    no_fragments,
    request_share,
    share_candidates,
)
from app.game.session import INVESTIGATOR, GameSession  # noqa: E402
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
SENDER = EXAMPLE["approvedEvent"]["payload"]["senderNpcId"]
RECIPIENT = CANDIDATE["recipientNpcId"]


def last_seen(session: GameSession, npc_id: str) -> str:
    return session.event_page(npc_id, 0, 200)["events"][-1]["eventId"]


def new_session(case) -> GameSession:
    """조사관이 진료소(선우)를 거쳐 카페(해원)로 간 세션. 두 주민이 각자 도착을 본다."""
    session = GameSession.new(case, SESSION_ID)
    for request_id, location_id in (("t-clinic", "clinic"), ("t-cafe", "cafe")):
        action = {"type": "travel", "locationId": location_id}
        session.act({"sessionId": SESSION_ID, "requestId": request_id, "action": action})
    return session


def example_fragments(cause: str) -> FragmentSource:
    """계약 예시의 발췌 하나만 해원에게 허용한다. TODO(#73): 사건 원본 발췌로 교체."""

    def fragments(session: GameSession, sender: str, cause_id: str) -> list[dict[str, Any]]:
        if sender == SENDER and cause_id == cause:
            return [{"candidate": dict(CANDIDATE), "summary": SUMMARY}]
        return []

    return fragments


@dataclass
class NpcToolsBridge:
    """게임 세션마다 A의 NpcSession을 두고, 호출마다 그 세션에 묶인 호스트 함수로 NpcTools를 만든다.

    NPC 상태와 이벤트 커서는 메모리에만 있다. 게임 저장본과 함께 저장·복원하는 방법은 서버·계약 차이 2-11이다.
    """

    fragments: FragmentSource = no_fragments
    states: dict[str, NpcSession] = field(default_factory=dict)
    cursors: dict[tuple[str, str], int] = field(default_factory=dict)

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
                session, caller.npc_id, arguments, may_share, fragments=self.fragments
            )

        tools = NpcTools(state, share_candidates=candidates, request_share=share)
        self._deliver(session, tools)
        result = tools.call_npc_tool(npc, call)
        self._deliver(session, tools)
        return result

    def _deliver(self, session: GameSession, tools: NpcTools) -> None:
        """주민마다 볼 수 있는 승인 전달 이벤트를 커서 순서대로 A의 상태에 넘긴다. 관계 신호는 아직 없다."""
        for npc in session.case.residents:
            key = (session.session_id, npc.id)
            page = session.event_page(npc.id, self.cursors.get(key, 0), 200)
            for event in page["events"]:
                if event["type"] == "information_shared":
                    tools.apply_approved_share(event)
            self.cursors[key] = page["scannedThroughSequence"]


async def scenario(store: SessionStore, case, bridge: NpcToolsBridge) -> dict[str, Any]:
    grants = {
        "tok-investigator": Grant(SESSION_ID, Principal.investigator()),
        "tok-sender": Grant(SESSION_ID, Principal.npc(SENDER)),
        "tok-recipient": Grant(SESSION_ID, Principal.npc(RECIPIENT)),
    }
    session = store.load(case, SESSION_ID)
    send = {
        "sessionId": SESSION_ID,
        "requestId": "r-share-1",
        "causationEventId": last_seen(session, SENDER),
        "candidate": CANDIDATE,
    }
    move = {
        "sessionId": SESSION_ID,
        "requestId": "m-1",
        "causationEventId": last_seen(session, RECIPIENT),
        "action": {"type": "move", "locationId": "cafe"},
    }
    server = create_server(store, grants, case=case, npc_tool_handler=bridge)
    async with Client(server) as client:

        async def call(name, arguments, token):
            result = await client.call_tool(name, arguments, meta={GRANT_META_KEY: token})
            return result.is_error, result.structured_content

        def memory(npc_id, token):
            return call("get_npc_memory", {"sessionId": SESSION_ID, "npcId": npc_id}, token)

        return {
            "tools": {tool.name for tool in (await client.list_tools()).tools},
            "investigator": await memory(SENDER, "tok-investigator"),
            "senderMemory": await memory(SENDER, "tok-sender"),
            "relationship": await call(
                "get_relationship",
                {"sessionId": SESSION_ID, "targetActorId": RECIPIENT},
                "tok-sender",
            ),
            "apart": await call("send_message", {**send, "requestId": "r-apart"}, "tok-sender"),
            "move": await call("request_npc_action", move, "tok-recipient"),
            "send": await call("send_message", send, "tok-sender"),
            "replay": await call("send_message", send, "tok-sender"),
            "conflict": await call(
                "send_message", {**send, "expectedStateVersion": 0}, "tok-sender"
            ),
            "recipientMemory": await memory(RECIPIENT, "tok-recipient"),
        }


def check(condition: bool, label: str) -> None:
    print(("ok   " if condition else "FAIL ") + label)
    if not condition:
        raise SystemExit(1)


def value(result) -> dict[str, Any]:
    return result[1]["outcome"].get("value") or result[1]["outcome"]["error"]


def main() -> None:
    case = load_case("case-01")
    with tempfile.TemporaryDirectory() as tmp:
        store = SessionStore(Path(tmp) / "game.sqlite3")
        try:
            initial = new_session(case)
            store.save(initial)
            bridge = NpcToolsBridge(fragments=example_fragments(last_seen(initial, SENDER)))
            out = asyncio.run(scenario(store, case, bridge))
            saved = store.load(case, SESSION_ID)
        finally:
            store.close()

    check({"get_npc_memory", "get_relationship", "send_message"} <= out["tools"], "도구 목록")
    check(
        out["investigator"][0] is True and value(out["investigator"])["code"] == "FORBIDDEN",
        "조사관의 NPC 도구 호출은 FORBIDDEN",
    )
    check(
        out["senderMemory"][0] is False and bool(value(out["senderMemory"])["memories"]),
        "해원 기억 조회(A 상태 모듈)",
    )
    check(
        out["relationship"][0] is False and "relationship" in value(out["relationship"]),
        "해원→선우 관계 조회",
    )
    check(
        value(out["apart"]).get("error", {}).get("code") == "NOT_HERE",
        "기본 실행 조건(같은 장소): 떨어져 있으면 NOT_HERE",
    )
    check(value(out["move"])["status"] == "accepted", "선우가 request_npc_action move로 카페 이동")
    sent = value(out["send"])
    check(
        out["send"][0] is False and sent["status"] == "accepted" and sent["replayed"] is False,
        "같은 장소가 된 뒤 전달 승인",
    )
    check(value(out["replay"]).get("replayed") is True, "같은 요청 재시도는 replayed")
    check(value(out["conflict"])["error"]["code"] == "REQUEST_CONFLICT", "같은 ID 다른 입력은 충돌")
    rows = [
        row
        for row in value(out["recipientMemory"])["memories"]
        if row.get("receivedEventId") == sent["eventId"]
    ]
    check(
        len(rows) == 1
        and rows[0]["kind"] == "transmitted"
        and rows[0]["summary"] == SUMMARY
        and rows[0]["sourceActorId"] == SENDER,
        "승인 이벤트가 선우의 전달 기억으로 한 번 반영",
    )
    shared = [
        event
        for event in saved.event_page(RECIPIENT, 0, 200)["events"]
        if event["type"] == "information_shared"
    ]
    investigator_ids = {e["eventId"] for e in saved.event_page(INVESTIGATOR, 0, 200)["events"]}
    public_ids = {e["eventId"] for e in saved.public_state()["events"]}
    check(
        [event["eventId"] for event in shared] == [sent["eventId"]]
        and sent["eventId"] not in investigator_ids | public_ids,
        "승인 이벤트는 저장본 서버 이벤트에 남고 조사관에게는 보이지 않음",
    )
    print("NPC 도구 연결 통합 검사 통과")


if __name__ == "__main__":
    main()
