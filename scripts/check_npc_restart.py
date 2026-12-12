"""B 측 재접속 검사(TodoList 5-1, 서버·계약 차이 2-11): 프로세스를 다시 열어도 게임·NPC 상태가 이어진다.

A의 제품 진입점(`agent.app.play.product_app`)을 같은 게임 저장본(`game.db`)과 NPC 저장본(`npc.db`)으로
두 번 연다. #82 합의(12/07)대로 두 저장본은 분리되어 있고 세션 ID로 이어진다. 확인하는 것:

1. 첫 실행에서 조사관 행동·NPC 이동이 반영되고 NPC 호스트가 모든 이벤트를 소비한다(`afterSequence`).
2. 다시 연 뒤 같은 쿠키로 같은 세션·공개 상태·NPC 체크포인트·NPC 기억을 그대로 본다.
3. 다시 연 뒤의 새 이벤트는 저장된 커서 다음부터만 소비해 이전 이벤트를 다시 처리하지 않는다.
4. "새 조사"는 새 세션 ID와 새 NPC 체크포인트로 같은 초기 조건에서 시작한다.

외부 모델은 부르지 않는다(Skill 호출 0회로 제한하고, 부르면 실패한다).
실행: 게임 서버 의존성(fastapi·uvicorn)을 함께 설치한 에이전트 환경에서 `python scripts/check_npc_restart.py`
(`scripts/check_npc_product.py`와 같은 환경, docs/npc-product-runtime.md "고정 모델 통합 검증")
"""

import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "game/server")]

import httpx2  # noqa: E402
from app.api.routes import COOKIE_NAME  # noqa: E402
from app.game.npc_share import case_fragments  # noqa: E402
from app.mcp.server import GRANT_META_KEY  # noqa: E402
from mcp import Client  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

from agent.app.npc.autonomy import Limits  # noqa: E402
from agent.app.play import product_app  # noqa: E402

NPCS = ("taeseok", "yeojin", "haewon", "seonwoo")


def offline(*_):
    raise AssertionError("재접속 검사는 모델을 부르지 않는다")


class Run:
    """제품 진입점 하나를 열고 HTTP·MCP 호출을 돕는다."""

    def __init__(self, root: Path, cookie: str | None = None):
        self.root, self.cookie = root, cookie

    async def __aenter__(self):
        self._product = product_app(
            self.root / "game.db",
            self.root / "npc.db",
            FunctionModel(offline),
            limits=Limits(skill_requests=0),
        )
        self.app, self.server, self.bridge, self.grants = await self._product.__aenter__()
        self._lifespan = self.app.router.lifespan_context(self.app)
        await self._lifespan.__aenter__()
        cookies = {COOKIE_NAME: self.cookie} if self.cookie else None
        self.http = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=self.app),
            base_url="http://game.test",
            cookies=cookies,
        )
        self.sdk = Client(self.server)
        await self.sdk.__aenter__()
        state = (await self.http.get("/api/session")).json()
        self.session = state["sessionId"]
        return self

    async def __aexit__(self, *exc):
        await self.sdk.__aexit__(*exc)
        await self.http.aclose()
        await self._lifespan.__aexit__(*exc)
        await self._product.__aexit__(*exc)

    def game(self):
        return self.bridge._reader.load(self.bridge.case, self.session)

    def checkpoint(self):
        return self.bridge._store.load(self.session)

    async def act(self, request_id, action):
        response = await self.http.post(
            "/api/actions",
            json={"sessionId": self.session, "requestId": request_id, "action": action},
        )
        return response.json()["result"]

    async def call(self, name, actor, **fields):
        token = next(
            token
            for token, grant in self.grants.items()
            if grant.session_id == self.session
            and (
                (actor == "investigator" and grant.principal.role == actor)
                or grant.principal.npc_id == actor
            )
        )
        result = await self.sdk.call_tool(
            name, {"sessionId": self.session, **fields}, meta={GRANT_META_KEY: token}
        )
        return result.structured_content["outcome"]

    async def settled(self):
        """NPC 호스트가 지금까지의 서버 이벤트를 모두 소비할 때까지 기다린다."""
        async with asyncio.timeout(10):
            while self.checkpoint()["afterSequence"] != self.game().latest_sequence:
                await asyncio.sleep(0.03)

    async def memories(self):
        rows = {}
        for npc in NPCS:
            outcome = await self.call("get_npc_memory", npc, npcId=npc)
            assert outcome["kind"] == "ok", outcome
            rows[npc] = outcome["value"]
        return rows


def comparable(value):
    """세션마다 달라지는 식별자(세션 ID·이벤트 ID)를 지우고 같은 초기 조건인지 비교한다."""
    if isinstance(value, dict):
        return {
            key: comparable(item)
            for key, item in value.items()
            if key not in ("sessionId", "eventId", "sourceEventId", "causationEventId")
        }
    if isinstance(value, list):
        return [comparable(item) for item in value]
    return value


async def scenario(root: Path):
    async with Run(root) as first:
        await first.settled()
        initial_public = first.game().public_state()
        initial_memories = await first.memories()
        for request_id, action in (
            ("t-0", {"type": "travel", "locationId": "clinic"}),
            ("t-1", {"type": "travel", "locationId": "archive"}),
            ("i-1", {"type": "inspect", "objectId": "call"}),
            ("t-2", {"type": "travel", "locationId": "cafe"}),
        ):
            assert (await first.act(request_id, action))["status"] == "accepted", request_id
        cause = first.game().event_page("seonwoo", 0)["events"][-1]["eventId"]
        moved = await first.call(
            "request_npc_action",
            "seonwoo",
            requestId="move-1",
            causationEventId=cause,
            action={"type": "move", "locationId": "cafe"},
        )
        assert moved["value"]["status"] == "accepted", moved
        # 모델 없이 새 NPC 기억을 만든다: 카페로 온 선우가 처음부터 아는 E09 발췌를 해원에게 전한다(#82).
        cause = first.game().event_page("seonwoo", 0)["events"][-1]["eventId"]
        candidate = next(
            row["candidate"]
            for row in case_fragments(first.game(), "seonwoo", cause)
            if row["candidate"]["recipientNpcId"] == "haewon"
        )
        shared = await first.call(
            "send_message",
            "seonwoo",
            requestId="share-1",
            causationEventId=cause,
            candidate=candidate,
        )
        assert shared["value"]["status"] == "accepted", shared
        await first.settled()
        session = first.session
        public = first.game().public_state()
        checkpoint = first.checkpoint()
        memories = await first.memories()
        assert checkpoint["afterSequence"] == first.game().latest_sequence > 0
        assert memories != initial_memories, "실행 중 새 NPC 기억이 생겨야 재개를 확인할 수 있다"
        assert any(
            row["kind"] == "transmitted" and row["originSourceRef"] == candidate["sourceRef"]
            for row in memories["haewon"]["memories"]
        )

    async with Run(root, cookie=session) as second:
        assert second.session == session, "같은 쿠키로 같은 세션을 이어 본다"
        assert second.game().public_state() == public
        assert second.game().npc_location("seonwoo") == "cafe"
        assert second.checkpoint() == checkpoint
        assert await second.memories() == memories
        # 다시 연 뒤 새 이벤트는 저장된 커서 다음부터 소비한다.
        before = second.checkpoint()["afterSequence"]
        assert (await second.act("t-3", {"type": "travel", "locationId": "square"}))[
            "status"
        ] == "accepted"
        await second.settled()
        after = second.checkpoint()["afterSequence"]
        assert after == second.game().latest_sequence > before
        resumed = await second.memories()
        for npc in NPCS:
            old = memories[npc]["memories"]
            assert resumed[npc]["memories"][: len(old)] == old, npc
            ids = [row["memoryId"] for row in resumed[npc]["memories"]]
            assert len(ids) == len(set(ids)), f"{npc} 기억 중복"
        # 같은 요청의 재전송은 다시 연 뒤에도 한 번만 반영된다.
        replay = await second.act("t-3", {"type": "travel", "locationId": "square"})
        assert replay.get("replayed") is True, replay

        fresh = (await second.http.post("/api/session")).json()["sessionId"]
        assert fresh != session
        second.session = fresh
        await second.settled()
        assert comparable(second.game().public_state()) == comparable(initial_public)
        assert comparable(await second.memories()) == comparable(initial_memories)
    print("restart: game SQLite + NPC SQLite resume, cursor continuity, new session passed")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        asyncio.run(scenario(Path(directory)))
