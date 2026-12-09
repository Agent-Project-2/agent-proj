"""#82 TodoList 3-21: NPC 정보 전달 호스트 함수와 NPC 도구 등록 경계.

A의 agent 패키지는 import하지 않는다. A의 `NpcTools`와의 실제 연결은 scripts/check_npc_tools_bridge.py에서
확인한다. 여기서는 처리 순서·중복 판별·실행 조건·이벤트 형식과 MCP 등록 경계를 대역 처리기로 본다.
"""

import asyncio
import json

import pytest
from app.game.npc_share import request_share, same_location, share_candidates
from app.game.session import CONTRACT_VERSION, GameSession
from app.game.store import SessionStore
from app.mcp.game_tools import Principal, call_game_tool
from app.mcp.npc_registration import NPC_TOOL_NAMES, call_npc_tool
from app.mcp.server import GRANT_META_KEY, Grant, create_server
from mcp import Client

SESSION_ID = "share-session"
SENDER = "haewon"
RECIPIENT = "seonwoo"
CANDIDATE = {
    "recipientNpcId": RECIPIENT,
    "fragmentId": "e04-time-contradiction",
    "sourceRef": {"type": "evidence", "id": "E04"},
}
SUMMARY = "태석의 자백 시각과 통화 기록의 시각이 맞지 않는다."


def travel(session, request_id, location_id):
    action = {"type": "travel", "locationId": location_id}
    result = session.act({"sessionId": SESSION_ID, "requestId": request_id, "action": action})
    assert result["status"] == "accepted"


def seen(session, npc_id):
    """NPC가 볼 수 있는 마지막 서버 이벤트 ID(원인 이벤트로 쓴다)."""
    return session.event_page(npc_id, 0, 200)["events"][-1]["eventId"]


def new_session(case):
    """조사관이 진료소(선우)를 거쳐 카페(해원)로 간 세션. 두 주민이 각자 도착을 본다."""
    session = GameSession.new(case, SESSION_ID)
    travel(session, "t-clinic", "clinic")
    travel(session, "t-cafe", "cafe")
    return session


@pytest.fixture
def session(case):
    return new_session(case)


@pytest.fixture
def cause(session):
    return seen(session, SENDER)


def fragments_for(cause_id):
    def fragments(game_session, sender, cause_id_):
        if sender == SENDER and cause_id_ == cause_id:
            return [{"candidate": json.loads(json.dumps(CANDIDATE)), "summary": SUMMARY}]
        return []

    return fragments


def args(cause, request_id="r-share-1", **overrides):
    return {
        "sessionId": SESSION_ID,
        "requestId": request_id,
        "causationEventId": cause,
        "candidate": json.loads(json.dumps(CANDIDATE)),
        **overrides,
    }


class Counter:
    def __init__(self, answer=True):
        self.answer = answer
        self.calls = 0

    def __call__(self):
        self.calls += 1
        return self.answer


def share(session, arguments, may_share, reachable=lambda *_: True):
    return request_share(
        session,
        SENDER,
        arguments,
        may_share,
        fragments=fragments_for(arguments.get("causationEventId")),
        reachable=reachable,
    )


def shares(session, viewer=RECIPIENT):
    return [
        event
        for event in session.event_page(viewer, 0, 200)["events"]
        if event["type"] == "information_shared"
    ]


def test_candidates_come_only_from_injected_fragments(session, cause):
    assert share_candidates(session, SENDER, cause) == []
    assert share_candidates(session, SENDER, cause, fragments_for(cause)) == [CANDIDATE]
    # 발신 NPC가 보지 못한 원인 이벤트·사건에 없는 주민은 후보가 없다.
    assert share_candidates(session, SENDER, "ev-000000000000", fragments_for(cause)) == []
    assert share_candidates(session, "nobody", cause, fragments_for(cause)) == []
    assert (
        share_candidates(session, RECIPIENT, seen(session, RECIPIENT), fragments_for(cause)) == []
    )


def test_default_condition_needs_same_location_and_follows_npc_move(session, cause, contract):
    """기본 실행 조건(같은 장소)은 규칙 일정과 승인된 NPC 이동(`move`)을 함께 본다."""
    assert not same_location(session, SENDER, RECIPIENT)
    apart = share(session, args(cause, "r-apart"), Counter(), reachable=same_location)
    assert apart["error"]["code"] == "NOT_HERE"

    move = {
        "sessionId": SESSION_ID,
        "requestId": "m-1",
        "causationEventId": seen(session, RECIPIENT),
        "action": {"type": "move", "locationId": "cafe"},
    }
    moved = call_game_tool(
        session, Principal.npc(RECIPIENT), {"name": "request_npc_action", "arguments": move}
    )
    assert moved["outcome"]["value"]["status"] == "accepted"
    assert same_location(session, SENDER, RECIPIENT)

    together = share(session, args(cause, "r-together"), Counter(), reachable=same_location)
    assert together["status"] == "accepted"
    contract(together, "WriteReceipt", "mcp")


def test_accepted_share_records_game_event_seen_only_by_recipient(session, cause, contract):
    version = session.state_version
    public_events = session.public_state()["events"]
    may = Counter()
    receipt = share(session, args(cause), may)
    assert receipt["status"] == "accepted" and receipt["replayed"] is False
    contract(receipt, "WriteReceipt", "mcp")
    assert may.calls == 1

    [event] = shares(session)
    assert event["eventId"] == receipt["eventId"]
    contract(event, "GameEvent")
    contract(event, "SharedInformationEvent")
    assert event["actorId"] == SENDER
    assert event["causationEventId"] == cause
    assert event["requestId"] == "r-share-1"
    assert event["locationId"] == "cafe"
    assert event["visibility"] == {"kind": "npc", "npcIds": [RECIPIENT]}
    assert event["payload"]["visibility"] == {"kind": "npc", "npcIds": [RECIPIENT]}
    assert event["payload"]["summary"] == SUMMARY == event["summary"]
    # 수신자 외 NPC와 조사관에게는 보이지 않고, 공개 상태·버전도 바뀌지 않는다.
    assert shares(session, SENDER) == []
    assert shares(session, "investigator") == []
    assert session.state_version == version
    assert session.public_state()["events"] == public_events


def test_replay_skips_may_share_and_conflict_is_rejected(session, cause):
    first = share(session, args(cause), Counter())
    exhausted = Counter(answer=False)
    replay = share(session, args(cause), exhausted)
    assert replay == {**first, "replayed": True}
    assert exhausted.calls == 0
    conflict = share(session, args(cause, expectedStateVersion=0), exhausted)
    assert conflict["error"]["code"] == "REQUEST_CONFLICT"
    assert len(shares(session)) == 1


def test_request_ids_are_shared_with_npc_actions(session, cause):
    """같은 NPC가 같은 요청 ID를 다른 도구에 쓰면 충돌이다(주체별 요청 기록 공유)."""
    move = {
        "sessionId": SESSION_ID,
        "requestId": "r-shared-id",
        "causationEventId": cause,
        "action": {"type": "move", "locationId": "square"},
    }
    call_game_tool(
        session, Principal.npc(SENDER), {"name": "request_npc_action", "arguments": move}
    )
    result = share(session, args(cause, "r-shared-id"), Counter())
    assert result["error"]["code"] == "REQUEST_CONFLICT"


def test_rejections_are_recorded_after_ledger_and_form_errors_are_not(session, cause):
    denied = share(session, args(cause, "r-deny"), Counter(answer=False))
    assert denied["error"]["code"] == "FORBIDDEN"
    assert share(session, args(cause, "r-deny"), Counter()) == {**denied, "replayed": True}

    stale = share(session, args(cause, "r-stale", expectedStateVersion=999), Counter())
    assert stale["error"]["code"] == "STALE_STATE"

    # 서버 발췌에 없는 후보는 may_share가 참이어도 거절한다.
    other = {**CANDIDATE, "fragmentId": "made-up"}
    made_up = share(session, args(cause, "r-fake", candidate=other), Counter())
    assert made_up["error"]["code"] == "FORBIDDEN"

    hidden = seen(session, RECIPIENT)  # 해원은 진료소 도착을 보지 못했다.
    for arguments, code in [
        (args(cause, "r-bad", sessionId="other-session"), "SESSION_MISMATCH"),
        (args("ev-000000000000", "r-bad"), "INVALID_REQUEST"),
        (args(hidden, "r-bad"), "INVALID_REQUEST"),
        (
            args(cause, "r-bad", candidate={**CANDIDATE, "recipientNpcId": SENDER}),
            "INVALID_REQUEST",
        ),
        (
            args(cause, "r-bad", candidate={**CANDIDATE, "recipientNpcId": "ghost"}),
            "INVALID_REQUEST",
        ),
        (args(cause, "r-bad", expectedStateVersion=True), "INVALID_REQUEST"),
        (args(cause, "r-bad", extra="x"), "INVALID_REQUEST"),
    ]:
        may = Counter()
        assert share(session, arguments, may)["error"]["code"] == code
        assert may.calls == 0
    # 형식·세션·원인 오류는 기록하지 않으므로 같은 ID로 올바르게 다시 보낼 수 있다.
    assert share(session, args(cause, "r-bad"), Counter())["status"] == "accepted"


def test_no_share_after_verdict(session, cause):
    claims = [
        {
            "claimType": "culprit",
            "valueId": "haewon",
            "basisRefs": [{"type": "evidence", "id": "E01"}],
        }
    ]
    report = {"type": "submit_deduction", "claims": claims}
    session.act({"sessionId": SESSION_ID, "requestId": "d-1", "action": report})
    assert session.verdict is not None
    may = Counter()
    assert share(session, args(cause), may)["error"]["code"] == "UNAVAILABLE"
    assert may.calls == 0


def test_may_share_exception_leaves_no_record(session, cause):
    def broken():
        raise RuntimeError("npc state unavailable")

    with pytest.raises(RuntimeError):
        share(session, args(cause), broken)
    assert shares(session) == []
    assert share(session, args(cause), Counter())["status"] == "accepted"


def test_share_survives_snapshot(case, session, cause):
    share(session, args(cause), Counter())
    restored = GameSession.from_snapshot(case, session.to_snapshot())
    assert shares(restored) == shares(session)
    assert share(restored, args(cause), Counter(answer=False))["replayed"] is True


def versioned(name, value):
    return {
        "contractVersion": CONTRACT_VERSION,
        "name": name,
        "outcome": {"kind": "ok", "value": value},
    }


def test_call_npc_tool_forbids_without_handler_or_for_investigator(session):
    call = {"name": "get_npc_memory", "arguments": {"sessionId": SESSION_ID, "npcId": SENDER}}
    calls = []

    def handler(principal, game_session, tool_call):
        calls.append(principal)
        return versioned(tool_call["name"], {"memories": []})

    for handler_, principal in [
        (None, Principal.npc(SENDER)),
        (handler, Principal.investigator()),
        (handler, Principal.npc("ghost")),
    ]:
        result = call_npc_tool(handler_, session, principal, call)
        assert result["contractVersion"] == CONTRACT_VERSION
        assert result["outcome"]["error"]["code"] == "FORBIDDEN"
    assert calls == []
    assert call_npc_tool(handler, session, Principal.npc(SENDER), call)["outcome"]["kind"] == "ok"

    for bad in [{"name": "other"}, {"name": "get_npc_memory", "outcome": {"kind": "ok"}}]:
        with pytest.raises(TypeError):
            call_npc_tool(lambda *_, bad=bad: bad, session, Principal.npc(SENDER), call)


def run_server(tmp_path, case, handler, script):
    store = SessionStore(tmp_path / "game.sqlite3")
    store.save(new_session(case))
    grants = {
        "tok-investigator": Grant(SESSION_ID, Principal.investigator()),
        "tok-npc-haewon": Grant(SESSION_ID, Principal.npc(SENDER)),
    }
    server = create_server(store, grants, case=case, npc_tool_handler=handler)

    async def main():
        async with Client(server) as client:
            return await script(client)

    try:
        return asyncio.run(main()), store.load(case, SESSION_ID)
    finally:
        store.close()


def test_mcp_lists_npc_tools_only_with_handler(tmp_path, case):
    async def names(client):
        return {tool.name: tool for tool in (await client.list_tools()).tools}

    without, _ = run_server(tmp_path / "a", case, None, names)
    assert not NPC_TOOL_NAMES & set(without)
    with_handler, _ = run_server(tmp_path / "b", case, lambda *_: None, names)
    assert NPC_TOOL_NAMES <= set(with_handler)
    send = with_handler["send_message"].input_schema
    assert "$ref" not in json.dumps(send)
    assert send["properties"]["candidate"]["required"] == [
        "recipientNpcId",
        "fragmentId",
        "sourceRef",
    ]


def test_normal_game_run_requires_npc_tool_handler(tmp_path, case):
    """#82 합의 7: 정상 게임 실행은 처리기 없이 띄우지 않고, 띄우면 필수 NPC 도구가 모두 목록에 있다."""
    store = SessionStore(tmp_path / "game.sqlite3")
    try:
        with pytest.raises(ValueError, match="NPC 도구 처리기"):
            create_server(store, {}, case=case, require_npc_tools=True)
        server = create_server(
            store, {}, case=case, npc_tool_handler=lambda *_: None, require_npc_tools=True
        )

        async def main():
            async with Client(server) as client:
                return {tool.name for tool in (await client.list_tools()).tools}

        assert NPC_TOOL_NAMES <= asyncio.run(main())
    finally:
        store.close()


def test_mcp_routes_npc_principal_to_handler_and_saves_share(tmp_path, case, contract):
    seen_calls = []

    def handler(principal, game_session, call):
        seen_calls.append((principal, game_session.session_id, call["name"]))
        arguments = call["arguments"]
        receipt = request_share(
            game_session,
            principal.npc_id,
            arguments,
            lambda: True,
            fragments=fragments_for(arguments["causationEventId"]),
            reachable=lambda *_: True,
        )
        return versioned(call["name"], receipt)

    async def script(client):
        cause = seen(new_session(case), SENDER)
        results = []
        for token in ("tok-investigator", "tok-npc-haewon"):
            result = await client.call_tool(
                "send_message", args(cause), meta={GRANT_META_KEY: token}
            )
            results.append((result.is_error, result.structured_content))
        return results

    (forbidden, accepted), stored = run_server(tmp_path, case, handler, script)
    assert forbidden[0] is True
    assert forbidden[1]["outcome"]["error"]["code"] == "FORBIDDEN"
    assert accepted[0] is False
    contract(accepted[1], "VersionedResult", "mcp")
    assert accepted[1]["outcome"]["value"]["status"] == "accepted"
    assert seen_calls == [(Principal.npc(SENDER), SESSION_ID, "send_message")]
    [event] = shares(stored)
    assert event["eventId"] == accepted[1]["outcome"]["value"]["eventId"]
