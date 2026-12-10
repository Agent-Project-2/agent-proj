"""MCP `present_evidence`의 면담 응답을 쓰기 잠금 밖에서 기다린다(서버·계약 차이 1-4, #82).

HTTP `POST /api/actions`와 같은 순서다. 첫 검증은 문맥만 만들고 저장하지 않으며, 응답을 기다리는
동안 같은 서버의 다른 호출이 처리된다. 적용 직전 최신 세션의 문맥이 처음과 다르면 `not_sent` 실패다.
공식 MCP SDK의 메모리 연결로 `create_server`를 직접 띄운다.
"""

import asyncio

from app.game.session import GameSession
from app.game.store import SessionStore
from app.mcp.game_tools import Principal
from app.mcp.server import GRANT_META_KEY, Grant, create_server
from mcp import Client

SESSION_ID = "interview-session"
TOKEN = "tok-investigator"
PRESENT = {
    "sessionId": SESSION_ID,
    "requestId": "mcp-present",
    "npcId": "yeojin",
    "evidenceId": "E02",
}


def new_session(case):
    """E01·E02·E03을 확보하고 기록관(여진)에 선 조사관 세션."""
    session = GameSession.new(case, SESSION_ID)
    steps = [
        {"type": "travel", "locationId": "office"},
        {"type": "inspect", "objectId": "scene-report"},
        {"type": "inspect", "objectId": "pass"},
        {"type": "travel", "locationId": "archive"},
    ]
    for index, action in enumerate(steps):
        payload = {"sessionId": SESSION_ID, "requestId": f"setup-{index}", "action": action}
        assert session.act(payload)["status"] == "accepted"
    return session


def run(tmp_path, case, responder, script, **options):
    store = SessionStore(tmp_path / "game.sqlite3")
    seeded = new_session(case)
    store.save(seeded)
    grants = {TOKEN: Grant(SESSION_ID, Principal.investigator())}
    server = create_server(store, grants, case=case, responder=responder, **options)

    async def main():
        async with Client(server) as client:

            async def call(name, arguments):
                result = await client.call_tool(name, arguments, meta={GRANT_META_KEY: TOKEN})
                outcome = result.structured_content["outcome"]
                return outcome.get("value", outcome.get("error"))

            return await script(call, seeded)

    try:
        return asyncio.run(main()), store.load(case, SESSION_ID)
    finally:
        store.close()


def reply(context, utterance):
    return {
        "sessionId": context["sessionId"],
        "requestId": context["requestId"],
        "npcId": context["npcId"],
        "status": "proposed",
        "utterance": utterance,
        "basisRefs": [],
        "decision": {"decision": "withhold", "reason": "no_candidate"},
    }


def interviews(session):
    return session.public_state()["interviews"].get("yeojin", [])


def test_async_responder_is_awaited_and_saved(tmp_path, case, contract):
    asked = []

    async def responder(context):
        asked.append(context)
        await asyncio.sleep(0)
        return reply(context, "비동기 응답")

    value, after = run(tmp_path, case, responder, lambda call, _: call("present_evidence", PRESENT))
    contract(value, "VersionedActionResult")
    assert value["status"] == "accepted"
    assert value["message"] == "비동기 응답"
    assert value["displayKind"] == "dialogue"
    # 첫 검증과 적용 직전 검증 가운데 응답기는 한 번만 불린다.
    assert len(asked) == 1
    assert interviews(after)[-1]["presentedEvidenceId"] == "E02"


def test_other_calls_run_while_waiting_for_responder(tmp_path, case):
    """응답을 기다리는 동안 쓰기 잠금을 잡지 않으므로 같은 서버의 조회가 먼저 끝난다."""
    started, release = asyncio.Event(), asyncio.Event()

    async def responder(context):
        started.set()
        await release.wait()
        return reply(context, "늦게 온 응답")

    async def script(call, _):
        present = asyncio.create_task(call("present_evidence", PRESENT))
        await asyncio.wait_for(started.wait(), 5)
        world = await asyncio.wait_for(call("get_world_state", {"sessionId": SESSION_ID}), 5)
        release.set()
        return world, await present

    (world, value), after = run(tmp_path, case, responder, script)
    assert world["locationId"] == "archive"
    assert value["status"] == "accepted"
    assert value["message"] == "늦게 온 응답"
    assert interviews(after)[-1]["text"] == "늦게 온 응답"


def test_state_change_while_responding_is_not_applied(tmp_path, case):
    """기다리는 사이 상태가 바뀌면 그 응답은 적용하지 않고, 같은 요청 ID를 다시 보내면 새로 묻는다."""
    started, release = asyncio.Event(), asyncio.Event()
    versions = []

    async def responder(context):
        versions.append(context["stateVersion"])
        if len(versions) == 1:
            started.set()
            await release.wait()
        return reply(context, f"응답 {len(versions)}")

    async def script(call, seeded):
        present = asyncio.create_task(call("present_evidence", PRESENT))
        await asyncio.wait_for(started.wait(), 5)
        note = await call(
            "add_investigation_record",
            {
                "sessionId": SESSION_ID,
                "requestId": "note-while-waiting",
                "causationEventId": seeded.public_state()["events"][-1]["eventId"],
                "record": {
                    "kind": "link",
                    "summary": "출입증과 조사표는 같은 현장에서 나왔다.",
                    "basisRefs": [
                        {"type": "evidence", "id": "E02"},
                        {"type": "evidence", "id": "E03"},
                    ],
                },
            },
        )
        release.set()
        first = await present
        retried = await call("present_evidence", PRESENT)
        return note, first, retried

    (note, first, retried), after = run(tmp_path, case, responder, script)
    assert note["status"] == "accepted"
    assert first["status"] == "failed"
    assert first["error"]["code"] == "RESPONSE_UNAVAILABLE"
    assert first["application"] == "not_sent"
    assert retried["status"] == "accepted"
    assert retried["message"] == "응답 2"
    assert versions[1] == versions[0] + 1
    assert [turn["text"] for turn in interviews(after)] == ["응답 2"]


def test_slow_responder_times_out_without_saving(tmp_path, case):
    before = new_session(case).to_snapshot()

    async def responder(context):
        await asyncio.sleep(1)
        return reply(context, "늦은 응답")

    value, after = run(
        tmp_path,
        case,
        responder,
        lambda call, _: call("present_evidence", PRESENT),
        interview_timeout=0.05,
    )
    assert value["status"] == "failed"
    assert value["error"]["code"] == "RESPONSE_UNAVAILABLE"
    assert value["application"] == "not_sent"
    assert after.to_snapshot() == before


def test_rule_rejection_does_not_call_responder(tmp_path, case):
    """미획득 증거처럼 첫 검증에서 거절되면 응답기를 부르지 않고 거절을 기록한다."""
    asked = []

    def responder(context):
        asked.append(context)
        return reply(context, "불리면 안 됨")

    arguments = {**PRESENT, "requestId": "mcp-missing", "evidenceId": "E09"}

    async def script(call, _):
        return await call("present_evidence", arguments), await call("present_evidence", arguments)

    (first, again), _ = run(tmp_path, case, responder, script)
    assert asked == []
    assert first["status"] == "rejected"
    assert first["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"
    assert again["replayed"] is True
