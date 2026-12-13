"""#16 합의: NPC 만남 요청(`request_meeting`)의 검증과 실행.

요청은 상대 주민에게 전해지기만 하고 만남·이동을 확정하지 않는다. 받아들일지는 상대 주민의 NPC
판단(A)이며, 받아들이면 상대가 요청한 장소로 이동(`move`)을 요청한다.
"""

import pytest
from app.game.session import GameSession
from app.mcp.game_tools import Principal, call_game_tool

HAEWON = Principal.npc("haewon")
TAESEOK = Principal.npc("taeseok")


@pytest.fixture
def session(case):
    """조사관이 카페로 이동한 세션. 해원은 카페, 태석은 마을 광장에 있다."""
    session = GameSession.new(case, "s-meet")
    travel = {"type": "travel", "locationId": "cafe"}
    assert session.act({"sessionId": "s-meet", "requestId": "t-1", "action": travel})["status"] == (
        "accepted"
    )
    assert session.npc_location("haewon") == "cafe"
    assert session.npc_location("taeseok") == "square"
    return session


def latest_seen(session, npc_id):
    return session.event_page(npc_id, 0, 200)["events"][-1]["eventId"]


@pytest.fixture
def call(session, contract):
    """MCP 도구 경로로 부르고 호출·결과·서버 이벤트가 공통 계약 형식인지 함께 확인한다."""

    def run(principal, request_id, action, causation=None):
        args = {
            "sessionId": session.session_id,
            "requestId": request_id,
            "causationEventId": causation or latest_seen(session, principal.npc_id),
            "action": action,
        }
        tool_call = {"name": "request_npc_action", "arguments": args}
        contract(tool_call, "Call", schema="mcp")
        result = call_game_tool(session, principal, tool_call)
        contract(result, "VersionedResult", schema="mcp")
        for event in session.event_page("investigator", 0, 200)["events"]:
            contract(event, "GameEvent")
        return result["outcome"]["value"]

    return run


def meeting(target):
    return {"type": "request_meeting", "targetNpcId": target}


def test_meeting_request_reaches_only_the_two_residents(session, call, contract):
    before_public = session.public_state()
    before_version = session.state_version
    receipt = call(HAEWON, "meet-1", meeting("taeseok"))
    assert receipt == {
        "status": "accepted",
        "requestId": "meet-1",
        "eventId": receipt["eventId"],
        "replayed": False,
    }
    # 요청만으로 이동·만남이 확정되지 않는다. 조사관 공개 상태와 버전도 그대로다.
    assert session.npc_location("haewon") == "cafe"
    assert session.npc_location("taeseok") == "square"
    assert session.public_state() == before_public
    assert session.state_version == before_version

    event = session.event_page("taeseok", 0, 200)["events"][-1]
    contract(event, "GameEvent")
    assert event["eventId"] == receipt["eventId"]
    assert event["type"] == "npc_action_applied"
    assert event["actorId"] == "haewon"
    assert event["locationId"] == "cafe"
    assert event["payload"] == {"npcId": "haewon", "action": meeting("taeseok")}
    assert event["visibility"] == {"kind": "npc", "npcIds": ["haewon", "taeseok"]}
    assert "만나자고" in event["summary"]
    for outsider in ("yeojin", "seonwoo"):
        seen = {e["eventId"] for e in session.event_page(outsider, 0, 200)["events"]}
        assert receipt["eventId"] not in seen


def test_target_accepts_by_moving_and_then_request_is_unnecessary(session, call):
    request = call(HAEWON, "meet-1", meeting("taeseok"))
    # 태석의 NPC 판단이 받아들이면 요청 이벤트를 원인으로 요청한 장소로 이동한다.
    move = call(TAESEOK, "go-1", {"type": "move", "locationId": "cafe"})
    assert move["status"] == "accepted"
    assert session.npc_location("taeseok") == "cafe"
    moved = session.event_page("taeseok", 0, 200)["events"][-1]
    assert moved["causationEventId"] == request["eventId"]
    # 이미 같은 장소면 다시 청할 필요가 없다.
    again = call(HAEWON, "meet-2", meeting("taeseok"))
    assert again["status"] == "rejected"
    assert again["error"]["code"] == "UNAVAILABLE"


def test_meeting_request_is_replayed_once(session, call):
    cause = latest_seen(session, "haewon")
    first = call(HAEWON, "meet-1", meeting("taeseok"), cause)
    count = session.latest_sequence
    assert call(HAEWON, "meet-1", meeting("taeseok"), cause) == {**first, "replayed": True}
    assert session.latest_sequence == count
    conflict = call(HAEWON, "meet-1", meeting("yeojin"), cause)
    assert conflict["error"]["code"] == "REQUEST_CONFLICT"


def test_meeting_request_survives_snapshot(session, case):
    args = {
        "sessionId": session.session_id,
        "requestId": "meet-1",
        "causationEventId": latest_seen(session, "haewon"),
        "action": meeting("taeseok"),
    }
    receipt = session.request_npc_action("haewon", args)
    restored = GameSession.from_snapshot(case, session.to_snapshot())
    seen = {e["eventId"] for e in restored.event_page("taeseok", 0, 200)["events"]}
    assert receipt["eventId"] in seen
    assert restored.request_npc_action("haewon", args) == {**receipt, "replayed": True}
