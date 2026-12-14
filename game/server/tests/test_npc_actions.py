"""#82 TodoList 3-23: NPC 주요 행동 요청(`request_npc_action`)의 권한 검증과 실행.

NPC 이동을 실행한다. 공식 진술·정정은 test_statements.py, 자료 제공은 test_voluntary_offer.py, 만남 요청은 test_npc_meeting.py에서 확인한다.
"""

import pytest
from app.game.session import GameSession
from app.mcp.game_tools import Principal, call_game_tool

HAEWON = Principal.npc("haewon")


@pytest.fixture
def session(case):
    """조사관이 해원의 카페로 이동한 세션. 해원은 그 도착을 보고, 그 이벤트를 원인으로 행동을 요청한다."""
    session = GameSession.new(case, "s-npc")
    travel = {"type": "travel", "locationId": "cafe"}
    assert session.act({"sessionId": "s-npc", "requestId": "t-1", "action": travel})["status"] == (
        "accepted"
    )
    return session


def latest_seen(session, npc_id):
    """NPC가 볼 수 있는 마지막 서버 이벤트 ID(원인 이벤트로 쓴다)."""
    return session.event_page(npc_id, 0, 200)["events"][-1]["eventId"]


def arguments(session, request_id, action, causation=None, **extra):
    return {
        "sessionId": session.session_id,
        "requestId": request_id,
        "causationEventId": causation or latest_seen(session, "haewon"),
        "action": action,
        **extra,
    }


@pytest.fixture
def request_action(session, contract):
    """MCP 도구 경로로 호출하고 호출·결과·이벤트가 공통 계약 형식인지 함께 확인한다."""

    def run(principal, args):
        call = {"name": "request_npc_action", "arguments": args}
        contract(call, "Call", schema="mcp")
        result = call_game_tool(session, principal, call)
        contract(result, "VersionedResult", schema="mcp")
        for event in session.event_page("investigator", 0, 200)["events"]:
            contract(event, "GameEvent")
        return result["outcome"]

    return run


def move(location_id):
    return {"type": "move", "locationId": location_id}


def test_npc_move_updates_location_event_and_public_state(session, request_action, contract):
    origin = session.npc_location("haewon")
    assert origin == "cafe"
    before_version = session.state_version
    outcome = request_action(HAEWON, arguments(session, "m-1", move("square")))

    receipt = outcome["value"]
    assert receipt == {
        "status": "accepted",
        "requestId": "m-1",
        "eventId": receipt["eventId"],
        "replayed": False,
    }
    assert session.npc_location("haewon") == "square"
    public = session.public_state()
    contract(public, "VersionedPublicSession")
    resident = next(r for r in public["residents"] if r["id"] == "haewon")
    assert resident["locationId"] == "square"
    assert "haewon" in next(p for p in public["places"] if p["id"] == "square")["residents"]
    # 주민 위치는 지도에 공개되므로 공개 요약을 남기고 상태 버전이 오른다. 시각은 그대로다.
    minute = session.game_minute
    assert session.state_version == before_version + 1
    summary = public["events"][-1]
    assert summary == {
        "eventId": receipt["eventId"],
        "type": "npc_action_applied",
        "gameMinute": minute,
        "locationId": "square",
        "sourceId": "haewon",
        "text": "윤해원이 무연리 광장으로 자리를 옮겼다.",
    }

    event = session.event_page("haewon", 0, 200)["events"][-1]
    assert event["eventId"] == receipt["eventId"]
    assert event["type"] == "npc_action_applied"
    assert event["actorId"] == "haewon"
    assert event["requestId"] == "m-1"
    assert event["locationId"] == "square"
    assert event["payload"] == {"npcId": "haewon", "action": move("square")}
    assert event["visibility"]["kind"] == "npc"
    assert "haewon" in event["visibility"]["npcIds"]


def test_move_is_seen_only_by_npcs_at_origin_or_destination(session, request_action):
    placements = session.resident_placements()
    request_action(HAEWON, arguments(session, "m-1", move("square")))
    event = session.event_page("haewon", 0, 200)["events"][-1]
    watchers = set(event["visibility"]["npcIds"])
    expected = {"haewon"} | {
        npc_id
        for npc_id, placement in placements.items()
        if placement["locationId"] in ("cafe", "square")
    }
    assert watchers == expected
    for npc_id, placement in placements.items():
        seen = any(
            e["eventId"] == event["eventId"] for e in session.event_page(npc_id, 0, 200)["events"]
        )
        assert seen is (npc_id in expected)


def test_moved_npc_leaves_interview_and_time_does_not_change(session):
    def respond(context):
        return "잠깐 자리를 비우겠습니다."

    question = {"type": "question", "npcId": "haewon", "text": "어디 가시죠?"}
    ask = {"sessionId": session.session_id, "requestId": "q-1", "action": question}
    assert session.act(ask, respond)["status"] == "accepted"
    minute = session.game_minute
    session.request_npc_action("haewon", arguments(session, "m-1", move("square")))
    assert session.game_minute == minute
    # 떠난 주민과는 면담할 수 없다. 조사관이 따라가면 다시 면담할 수 있다.
    assert session.act({**ask, "requestId": "q-2"}, respond)["error"]["code"] == "NOT_HERE"
    travel = {"type": "travel", "locationId": "square"}
    session.act({"sessionId": session.session_id, "requestId": "t-2", "action": travel})
    assert session.act({**ask, "requestId": "q-3"}, respond)["status"] == "accepted"


def test_same_request_is_replayed_and_conflict_is_detected(session, request_action):
    args = arguments(session, "m-1", move("square"))
    first = request_action(HAEWON, args)["value"]
    events = session.latest_sequence
    again = request_action(HAEWON, args)["value"]
    assert again == {**first, "replayed": True}
    assert session.latest_sequence == events
    conflict = request_action(HAEWON, {**args, "action": move("office")})["value"]
    assert conflict["status"] == "rejected"
    assert conflict["error"]["code"] == "REQUEST_CONFLICT"
    assert session.npc_location("haewon") == "square"


def test_request_ids_are_scoped_per_npc(session, request_action):
    # 해원이 광장으로 오면 광장의 태석도 그 도착을 보고, 그것을 원인으로 같은 요청 ID를 쓴다.
    request_action(HAEWON, arguments(session, "same-id", move("square")))
    other = Principal.npc("taeseok")
    args = arguments(session, "same-id", move("office"), causation=latest_seen(session, "taeseok"))
    receipt = request_action(other, args)["value"]
    assert receipt["status"] == "accepted" and receipt["replayed"] is False
    assert session.npc_location("taeseok") == "office"


def test_stale_state_is_stored_and_retried_with_new_id(session, request_action):
    args = arguments(session, "m-1", move("square"), expectedStateVersion=0)
    stale = request_action(HAEWON, args)["value"]
    assert stale["error"]["code"] == "STALE_STATE"
    assert request_action(HAEWON, args)["value"] == {**stale, "replayed": True}
    fresh = arguments(session, "m-2", move("square"), expectedStateVersion=session.state_version)
    assert request_action(HAEWON, fresh)["value"]["status"] == "accepted"


@pytest.mark.parametrize(
    ("action", "code"),
    [
        (move("cafe"), "UNAVAILABLE"),
        ({"type": "request_meeting", "targetNpcId": "haewon"}, "UNAVAILABLE"),
        ({"type": "offer_evidence", "evidenceId": "E04"}, "UNAVAILABLE"),
        ({"type": "publish_statement", "statementCandidateId": "cand-1"}, "UNAVAILABLE"),
        (
            {"type": "correct_statement", "statementId": "stmt-1", "statementCandidateId": "c"},
            "UNAVAILABLE",
        ),
    ],
    ids=["already-there", "meeting-self", "offer", "publish", "correct"],
)
def test_rule_rejections_are_recorded_without_state_change(session, request_action, action, code):
    before = session.public_state()
    events = session.latest_sequence
    receipt = request_action(HAEWON, arguments(session, "r-1", action))["value"]
    assert receipt["status"] == "rejected" and receipt["error"]["code"] == code
    assert session.public_state() == before
    assert session.latest_sequence == events
    replay = request_action(HAEWON, arguments(session, "r-1", action))["value"]
    assert replay == {**receipt, "replayed": True}


def test_no_actions_after_verdict(session, request_action):
    claims = [
        {
            "claimType": "culprit",
            "valueId": "taeseok",
            "basisRefs": [{"type": "evidence", "id": "E01"}],
        }
    ]
    deduce = {
        "sessionId": session.session_id,
        "requestId": "d-1",
        "action": {"type": "submit_deduction", "claims": claims},
    }
    assert session.act(deduce)["status"] == "accepted"
    receipt = request_action(HAEWON, arguments(session, "m-1", move("square")))["value"]
    assert receipt["error"]["code"] == "UNAVAILABLE"
    assert session.npc_location("haewon") == "cafe"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda a: {**a, "action": {"type": "move"}},
        lambda a: {**a, "action": {"type": "move", "locationId": "harbor"}},
        lambda a: {**a, "action": {"type": "move", "locationId": "square", "minute": 5}},
        lambda a: {**a, "action": {"type": "teleport", "locationId": "square"}},
        lambda a: {k: v for k, v in a.items() if k != "causationEventId"},
        lambda a: {**a, "causationEventId": "ev-000000000000"},
        lambda a: {**a, "expectedStateVersion": None},
        lambda a: {**a, "requestId": "bad id"},
        lambda a: {**a, "action": {"type": ["move"], "locationId": "square"}},
        lambda a: {**a, "action": {"type": {"name": "move"}, "locationId": "square"}},
        lambda a: {**a, "action": {"type": "move", "locationId": ["square"]}},
        lambda a: {**a, "action": {"type": "request_meeting", "targetNpcId": "nobody"}},
    ],
    ids=[
        "missing-field",
        "unknown-place",
        "extra-field",
        "unknown-type",
        "no-causation",
        "unseen-causation",
        "null-version",
        "bad-request-id",
        "list-type",
        "object-type",
        "list-location",
        "unknown-meeting-target",
    ],
)
def test_malformed_requests_are_tool_errors_without_record(session, mutate):
    args = mutate(arguments(session, "m-1", move("square")))
    before = session.to_snapshot()
    result = call_game_tool(session, HAEWON, {"name": "request_npc_action", "arguments": args})
    assert result["outcome"]["kind"] == "error"
    assert result["outcome"]["error"]["code"] == "INVALID_REQUEST"
    assert session.to_snapshot() == before


def test_causation_must_be_visible_to_requesting_npc(session):
    # 조사관만 보는 이벤트(초기 증거 획득)는 NPC가 원인으로 쓸 수 없다.
    hidden = next(
        e["eventId"]
        for e in session.event_page("investigator", 0, 200)["events"]
        if e["visibility"]["kind"] == "investigator"
    )
    args = arguments(session, "m-1", move("square"), causation=hidden)
    result = call_game_tool(session, HAEWON, {"name": "request_npc_action", "arguments": args})
    assert result["outcome"]["error"]["code"] == "INVALID_REQUEST"


def test_only_known_npcs_can_request_and_session_must_match(session):
    args = arguments(session, "m-1", move("square"))
    call = {"name": "request_npc_action", "arguments": args}
    investigator = call_game_tool(session, Principal.investigator(), call)
    assert investigator["outcome"]["error"]["code"] == "FORBIDDEN"
    stranger = call_game_tool(session, Principal.npc("nobody"), call)
    assert stranger["outcome"]["error"]["code"] == "FORBIDDEN"
    other = {**call, "arguments": {**args, "sessionId": "other-session"}}
    assert call_game_tool(session, HAEWON, other)["outcome"]["error"]["code"] == "SESSION_MISMATCH"


def test_npc_world_state_follows_move(session, request_action):
    request_action(HAEWON, arguments(session, "m-1", move("square")))
    call = {"name": "get_world_state", "arguments": {"sessionId": session.session_id}}
    value = call_game_tool(session, HAEWON, call)["outcome"]["value"]
    assert value["locationId"] == "square"
    assert value["residentIds"] == ["haewon"]


def test_move_survives_snapshot_and_old_snapshots_load(case, session):
    session.request_npc_action("haewon", arguments(session, "m-1", move("square")))
    restored = GameSession.from_snapshot(case, session.to_snapshot())
    assert restored.npc_location("haewon") == "square"
    assert restored.public_state() == session.public_state()
    # 이동 도입 전의 형식 3 저장본(npcLocations 없음)은 일정 위치로 이어서 쓴다.
    old = GameSession.new(case, "s-old").to_snapshot()
    del old["state"]["npcLocations"]
    assert GameSession.from_snapshot(case, old).npc_location("haewon") == "cafe"
