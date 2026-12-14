"""#14 공동 검증(TodoList 3-24~3-26)의 B 측 확인: 실제 MCP 호출 전후 상태·거부·중복·NPC 증거 조회 범위.

A의 제품 조립(`agent.app.play.product_app`)을 그대로 띄우고 공식 MCP SDK로 게임 서버를 호출한다.
CASE 01 원본과 실제 SQLite를 쓰며, 모델은 판단을 모두 보류하는 고정 함수로 둔다(외부 호출 0회).
NPC 기억·관계 반영과 재처리 중복 방지는 A 측 확인 범위(#14 A 항목, `check_npc_product.py`)다.
"""

import asyncio
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "game/server")]

import httpx2  # noqa: E402
from app.mcp.server import GRANT_META_KEY  # noqa: E402
from mcp import Client  # noqa: E402
from mcp.shared.exceptions import MCPError  # noqa: E402
from pydantic_ai.messages import ModelResponse, ToolCallPart, UserPromptPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

from agent.app.play import product_app  # noqa: E402

NPC_TOOLS = {"get_npc_memory", "get_relationship", "send_message"}
RESULTS: list[str] = []


def passed(label: str) -> None:
    RESULTS.append(label)
    print(f"  통과: {label}")


async def holding_model(messages, info):
    """Skill을 불러온 뒤 모든 판단을 보류한다. NPC가 스스로 상태를 바꾸지 않게 한다."""
    prompt = json.loads(
        next(
            part.content
            for message in messages
            for part in message.parts
            if isinstance(part, UserPromptPart)
        )
    )
    if not any(entry.active for entry in info.model_request_parameters.deferred_capabilities):
        skill = "social-decision" if prompt["task"] == "npc_event_action" else "interview-judgment"
        return ModelResponse(parts=[ToolCallPart("load_capability", {"id": skill})])
    if prompt["task"] == "npc_event_action":
        args = {"candidate": None, "grounds": []}
    else:
        args = {"purpose": "answer", "grounds": []}
    return ModelResponse(parts=[ToolCallPart("submit_judgment", args)])


def _plain(value):
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_plain(item) for item in value]
    if hasattr(value, "__dict__"):
        return _plain(vars(value))
    if hasattr(value, "__slots__"):
        return {name: _plain(getattr(value, name)) for name in value.__slots__}
    return value


def case_truth(case) -> str:
    """메모리의 사건 정의 전체(진실·증거·판정)를 직렬화한다. 호출 전후 비교에 쓴다."""
    return json.dumps(_plain(case), ensure_ascii=False, sort_keys=True, default=repr)


async def scenario(root: Path) -> None:
    async with product_app(root / "game.db", root / "npc.db", FunctionModel(holding_model)) as (
        app,
        server,
        bridge,
        grants,
    ):
        async with (
            app.router.lifespan_context(app),
            httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app), base_url="http://game.test"
            ) as http,
            Client(server) as sdk,
        ):
            session = (await http.get("/api/session")).json()["sessionId"]
            truth = case_truth(bridge.case)

            def game():
                return bridge._reader.load(bridge.case, session)

            def token_of(actor: str, session_id: str = session) -> str:
                return next(
                    token
                    for token, grant in grants.items()
                    if grant.session_id == session_id
                    and (
                        (actor == "investigator" and grant.principal.role == actor)
                        or grant.principal.npc_id == actor
                    )
                )

            async def raw(name, token, **fields):
                meta = {GRANT_META_KEY: token} if token is not None else None
                result = await sdk.call_tool(name, {"sessionId": session, **fields}, meta=meta)
                return result.structured_content["outcome"]

            async def call(name, actor, **fields):
                return await raw(name, token_of(actor), **fields)

            async def act(request, action):
                result = await http.post(
                    "/api/actions",
                    json={"sessionId": session, "requestId": request, "action": action},
                )
                return result.json()["result"]

            async def quiet():
                async with asyncio.timeout(10):
                    while bridge._store.load(session)["afterSequence"] != game().latest_sequence:
                        await asyncio.sleep(0.03)

            def snapshot():
                state = game()
                return {
                    "public": state.public_state(),
                    "sequence": state.latest_sequence,
                    "npcs": {npc.id: state.npc_location(npc.id) for npc in state.case.residents},
                    "evidence": [row["id"] for row in state.evidence_views()],
                }

            def error_code(outcome):
                if outcome.get("kind") == "error":
                    return outcome["error"]["code"]
                return outcome["value"]["error"]["code"]

            async def unchanged(label, coro):
                """거부 호출 전후에 공개 상태·이벤트 순번·NPC 위치·증거·사건 원본이 그대로인지 본다."""
                before = snapshot()
                outcome = await coro
                await quiet()
                assert snapshot() == before, label
                assert case_truth(game().case) == truth, label
                return outcome

            # ---- 등록: 정상 실행은 필수 NPC 도구를 포함해 등록한다 ----
            listed = {tool.name for tool in (await sdk.list_tools()).tools}
            assert NPC_TOOLS <= listed and "request_npc_action" in listed, listed
            assert len(grants) == 5
            passed("필수 NPC 도구 등록과 세션별 주체 grant 5개(조사관 1·주민 4)")

            # 원인 이벤트를 만들기 위한 조사관의 공식 경로 행동
            for place in ("clinic", "archive"):
                assert (await act(place, {"type": "travel", "locationId": place}))[
                    "status"
                ] == "accepted"
            await quiet()

            # ---- 3-24 실제 MCP 호출 전후 상태 ----
            before = snapshot()
            origin = before["npcs"]["seonwoo"]
            target = next(p for p in ("cafe", "clinic", "archive", "plaza") if p != origin)
            cause = game().event_page("seonwoo", 0)["events"][-1]["eventId"]
            move = {"type": "move", "locationId": target}
            moved = await call(
                "request_npc_action",
                "seonwoo",
                requestId="b-move",
                causationEventId=cause,
                action=move,
            )
            receipt = moved["value"]
            assert receipt["status"] == "accepted" and not receipt.get("replayed"), receipt
            await quiet()
            after = snapshot()
            assert after["npcs"]["seonwoo"] == target and origin != target
            assert {k: v for k, v in after["npcs"].items() if k != "seonwoo"} == {
                k: v for k, v in before["npcs"].items() if k != "seonwoo"
            }
            new_events = game().event_page("seonwoo", before["sequence"])["events"]
            assert len(new_events) == after["sequence"] - before["sequence"] >= 1
            assert receipt["eventId"] in {row["eventId"] for row in new_events}
            assert any(row.get("causationEventId") == cause for row in new_events)
            assert after["evidence"] == before["evidence"]
            assert case_truth(game().case) == truth
            lookup = await call("get_action_result", "seonwoo", requestId="b-move")
            assert lookup["value"]["status"] == "found", lookup
            passed(
                f"NPC 이동 {origin}→{target}: 위치·이벤트 {len(new_events)}건·원인 연결 반영,"
                " 다른 주민·증거·사건 원본 불변, 결과 조회 found"
            )

            # ---- 3-26 중복 처리 방지 ----
            replay = await unchanged(
                "같은 요청 재전송",
                call(
                    "request_npc_action",
                    "seonwoo",
                    requestId="b-move",
                    causationEventId=cause,
                    action=move,
                ),
            )
            assert replay["value"].get("replayed") is True
            assert replay["value"]["eventId"] == receipt["eventId"]
            passed("같은 requestId·같은 입력 재전송: replayed, 같은 eventId, 상태·이벤트 불변")

            conflict = await unchanged(
                "같은 ID 다른 입력",
                call(
                    "request_npc_action",
                    "seonwoo",
                    requestId="b-move",
                    causationEventId=cause,
                    action={"type": "move", "locationId": origin},
                ),
            )
            assert error_code(conflict) == "REQUEST_CONFLICT", conflict
            passed("같은 requestId·다른 입력: REQUEST_CONFLICT, 상태 불변")

            cross = await unchanged(
                "같은 ID 다른 도구",
                call(
                    "send_message",
                    "seonwoo",
                    requestId="b-move",
                    causationEventId=cause,
                    candidate={
                        "recipientNpcId": "haewon",
                        "fragmentId": "e04-call",
                        "sourceRef": {"type": "evidence", "id": "E04"},
                    },
                ),
            )
            assert error_code(cross) == "REQUEST_CONFLICT", cross
            passed("같은 requestId를 다른 도구(send_message)에 사용: REQUEST_CONFLICT")

            # 다른 주민이 같은 requestId로 유효한 요청을 보내면 중복 검사에 걸리지 않고
            # 독립된 새 요청으로 실행돼야 한다(무효 입력은 중복 검사 전에 거절되므로 쓰지 않는다).
            # 원인 이벤트는 요청 주체가 볼 수 있어야 하므로 볼 수 있는 이벤트가 있는 주민을 고른다.
            peer, peer_cause = next(
                (npc.id, page[-1]["eventId"])
                for npc in game().case.residents
                if npc.id != "seonwoo" and (page := game().event_page(npc.id, 0)["events"])
            )
            peer_before = snapshot()
            peer_origin = peer_before["npcs"][peer]
            peer_target = next(
                p for p in ("cafe", "clinic", "archive", "plaza") if p != peer_origin
            )
            other_actor = await call(
                "request_npc_action",
                peer,
                requestId="b-move",
                causationEventId=peer_cause,
                action={"type": "move", "locationId": peer_target},
            )
            peer_receipt = other_actor["value"]
            assert peer_receipt["status"] == "accepted", other_actor
            assert not peer_receipt.get("replayed"), other_actor
            assert peer_receipt["eventId"] != receipt["eventId"], other_actor
            await quiet()
            peer_after = snapshot()
            assert peer_after["npcs"][peer] == peer_target
            assert peer_after["npcs"]["seonwoo"] == peer_before["npcs"]["seonwoo"] == target
            assert peer_after["sequence"] > peer_before["sequence"]
            peer_lookup = await call("get_action_result", peer, requestId="b-move")
            assert peer_lookup["value"]["status"] == "found", peer_lookup
            assert peer_lookup["value"]["receipt"]["eventId"] == peer_receipt["eventId"], (
                peer_lookup
            )
            seonwoo_lookup = await call("get_action_result", "seonwoo", requestId="b-move")
            assert seonwoo_lookup["value"]["receipt"]["eventId"] == receipt["eventId"]
            passed(
                f"중복 키는 주체별: 다른 주민({peer})의 같은 requestId 유효 이동({peer_origin}→{peer_target})은"
                " replayed 없이 새 eventId로 독립 실행, 각 주체 결과 조회 분리"
            )

            # ---- 3-25 비허용 요청 거부 ----
            checks = [
                (
                    "사건에 없는 장소로 이동",
                    "INVALID_REQUEST",
                    call(
                        "request_npc_action",
                        "seonwoo",
                        requestId="b-bad-place",
                        causationEventId=cause,
                        action={"type": "move", "locationId": "moon"},
                    ),
                ),
                (
                    "조사관이 NPC 행동 요청",
                    "FORBIDDEN",
                    call(
                        "request_npc_action",
                        "investigator",
                        requestId="b-inv-move",
                        causationEventId=cause,
                        action=move,
                    ),
                ),
                ("grant 없는 호출", "FORBIDDEN", raw("get_world_state", None)),
                ("위조 grant 호출", "FORBIDDEN", raw("get_world_state", "forged-token")),
                (
                    "조사관의 NPC 기억 조회",
                    "FORBIDDEN",
                    call("get_npc_memory", "investigator", npcId="haewon"),
                ),
                (
                    "다른 주민의 기억 조회",
                    "FORBIDDEN",
                    call("get_npc_memory", "haewon", npcId="seonwoo"),
                ),
                (
                    "보유자가 아닌 주민의 자료 제공",
                    "UNAVAILABLE",
                    call(
                        "request_npc_action",
                        "seonwoo",
                        requestId="b-offer",
                        causationEventId=cause,
                        action={"type": "offer_evidence", "evidenceId": "E08"},
                    ),
                ),
                (
                    "만남 요청(미지원 행동)",
                    "UNAVAILABLE",
                    call(
                        "request_npc_action",
                        "seonwoo",
                        requestId="b-meet",
                        causationEventId=cause,
                        action={"type": "request_meeting", "targetNpcId": "haewon"},
                    ),
                ),
                (
                    "미확보 증거 조회",
                    "EVIDENCE_NOT_ACQUIRED",
                    call("get_accessible_evidence", "investigator", evidenceId="E16"),
                ),
            ]
            for label, code, coro in checks:
                outcome = await unchanged(label, coro)
                assert error_code(outcome) == code, (label, outcome)
                passed(f"{label}: {code}, 상태·사건 원본 불변")

            # ---- #14 1번 안: NPC 증거 조회는 제시받은 자료와 자기 보유 자료만 ----
            def evidence_ids(outcome):
                return [row["id"] for row in outcome["value"]["evidence"]]

            own = await unchanged("해원 증거 목록", call("get_accessible_evidence", "haewon"))
            assert evidence_ids(own) == ["E08", "E15"], own
            seonwoo_e09 = await call("get_accessible_evidence", "seonwoo", evidenceId="E09")
            assert (
                seonwoo_e09["value"]["evidence"][0]["detail"]
                == game().case.evidence["E09"]["detail"]
            )
            assert "E01" in snapshot()["evidence"]
            hidden = await unchanged(
                "조사관만 확보한 E01을 주민이 조회",
                call("get_accessible_evidence", "taeseok", evidenceId="E01"),
            )
            assert error_code(hidden) == "EVIDENCE_NOT_ACQUIRED", hidden
            spot = game().npc_location("taeseok")
            if game().location_id != spot:
                moved = await act("b-ev-travel", {"type": "travel", "locationId": spot})
                assert moved["status"] == "accepted", moved
            shown = await act(
                "b-ev-present",
                {"type": "present_evidence", "npcId": "taeseok", "evidenceId": "E01"},
            )
            assert shown["status"] == "accepted", shown
            await quiet()
            assert "E01" in evidence_ids(await call("get_accessible_evidence", "taeseok"))
            other = await call("get_accessible_evidence", "haewon", evidenceId="E01")
            assert error_code(other) == "EVIDENCE_NOT_ACQUIRED", other
            passed(
                "NPC 증거 조회(#14 1번 안): 해원은 자기 자료 E08·E15만, 선우는 E09 두 발췌, 조사관만 가진"
                " E01은 숨김. 태석에게 제시한 뒤 태석만 E01을 보고 해원은 EVIDENCE_NOT_ACQUIRED, 조회는 상태 불변"
            )

            try:
                await sdk.call_tool("set_case_truth", {"sessionId": session})
            except MCPError as exc:
                assert "unknown_tool" in str(exc)
            else:
                raise AssertionError("등록되지 않은 도구가 실행됐다")
            assert case_truth(game().case) == truth
            passed("사건 진실 변경 도구 없음: 미등록 도구 호출은 unknown_tool")

            secret = json.dumps(await call("get_world_state", "investigator"), ensure_ascii=False)
            assert "truth" not in secret and "culprit" not in secret
            passed("조사관 세계 상태 조회에 사건 진실 필드 비노출")

            # ---- 세션 교체 뒤 이전 grant ----
            old_token = token_of("seonwoo")
            fresh = (await http.post("/api/session")).json()["sessionId"]
            assert fresh != session
            assert old_token not in grants
            stale = await raw("get_world_state", old_token)
            assert error_code(stale) == "FORBIDDEN", stale
            passed("새 세션 뒤 이전 세션 grant 제거: FORBIDDEN")

    print(f"B 측 #14 MCP 공동 검증 {len(RESULTS)}건 통과 (외부 모델 호출 0회)")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        asyncio.run(scenario(Path(directory)))
