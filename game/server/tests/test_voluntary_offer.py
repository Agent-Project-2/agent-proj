"""#6 TodoList 2-1·서버·계약 차이 2-5: NPC의 자발적 자료 제공(`offer_evidence`, #16 합의).

서버는 사실 조건(제공 가능 주민·미확보·같은 장소·판정 전)만 본다. 줄지 말지는 A의 NPC 판단이다.
"""

import pytest
from app.game.session import GameSession
from app.mcp.game_tools import Principal, call_game_tool

SID = "s-offer"


@pytest.fixture
def session(case):
    """조사관이 해원이 있는 카페에 도착한 세션."""
    session = GameSession.new(case, SID)
    travel = {"type": "travel", "locationId": "cafe"}
    assert session.act({"sessionId": SID, "requestId": "t-1", "action": travel})["status"] == (
        "accepted"
    )
    return session


def offer(session, npc_id, request_id, evidence_id, contract=None, causation=None):
    causation = causation or session.event_page(npc_id, 0, 200)["events"][-1]["eventId"]
    call = {
        "name": "request_npc_action",
        "arguments": {
            "sessionId": SID,
            "requestId": request_id,
            "causationEventId": causation,
            "action": {"type": "offer_evidence", "evidenceId": evidence_id},
        },
    }
    if contract is not None:
        contract(call, "Call", schema="mcp")
    outcome = call_game_tool(session, Principal.npc(npc_id), call)["outcome"]
    return outcome["value"]


def test_holder_offer_is_acquired_as_voluntary_disclosure(session, contract):
    version = session.state_version
    cause = session.event_page("haewon", 0, 200)["events"][-1]["eventId"]
    result = offer(session, "haewon", "o-1", "E08", contract=contract, causation=cause)
    assert result["status"] == "accepted"
    assert session.state_version == version + 1

    public = session.public_state()
    contract(public, "PublicSession")
    [item] = [e for e in public["evidence"] if e["id"] == "E08"]
    assert item["acquired"]["method"] == "voluntary_disclosure"
    assert item["acquired"]["sourceId"] == "haewon"
    assert item["acquired"]["eventId"] == result["eventId"]
    assert "voluntaryHolders" not in item
    assert public["events"][-1]["type"] == "npc_action_applied"
    assert any(r["id"] == "evidence.E08" for r in session.notebook_records())

    events = session.event_page("investigator", 0, 200)["events"]
    for event in events:
        contract(event, "GameEvent")
    acquired = [e for e in events if e["type"] == "evidence_acquired"][-1]
    assert acquired["payload"]["evidenceId"] == "E08"
    assert acquired["causationEventId"] == result["eventId"]
    # 제공 행동 이벤트는 제공한 NPC만 본다. 다른 NPC에게 어떤 자료인지 넘기지 않는다.
    assert any(
        e["eventId"] == result["eventId"] for e in session.event_page("haewon", 0, 200)["events"]
    )
    assert not any(
        e["eventId"] == result["eventId"] for e in session.event_page("taeseok", 0, 200)["events"]
    )

    # 재전송은 같은 결과를 재생하고, 새 요청으로 같은 자료를 다시 건네면 이미 확보해 거절한다.
    assert offer(session, "haewon", "o-1", "E08", causation=cause)["replayed"] is True
    assert offer(session, "haewon", "o-2", "E08")["error"]["code"] == "UNAVAILABLE"


@pytest.mark.parametrize(
    ("npc_id", "evidence_id"),
    [("taeseok", "E08"), ("haewon", "E04"), ("haewon", "E99"), ("seonwoo", "E09")],
)
def test_non_holder_or_unknown_evidence_is_unavailable(session, npc_id, evidence_id):
    # NPC가 원인 이벤트를 볼 수 있도록 조사관이 그 NPC가 있는 곳으로 간다(위치 조건도 맞춘다).
    travel = {"type": "travel", "locationId": session.npc_location(npc_id)}
    session.act({"sessionId": SID, "requestId": "t-2", "action": travel})
    before = session.evidence_views()
    result = offer(session, npc_id, "o-1", evidence_id)
    assert result["error"]["code"] == "UNAVAILABLE"
    assert session.evidence_views() == before


def test_offer_needs_investigator_at_same_place(session):
    travel = {"type": "travel", "locationId": "square"}
    session.act({"sessionId": SID, "requestId": "t-2", "action": travel})
    assert offer(session, "haewon", "o-1", "E15")["error"]["code"] == "NOT_HERE"
    assert "E15" not in {e["id"] for e in session.evidence_views()}


def test_offer_after_verdict_is_unavailable(session):
    submit = {"type": "submit_deduction", "claims": []}
    assert session.act({"sessionId": SID, "requestId": "d-1", "action": submit})["status"] == (
        "accepted"
    )
    assert offer(session, "haewon", "o-1", "E08")["error"]["code"] == "UNAVAILABLE"


def test_official_lookup_after_offer_keeps_first_source(session):
    """나중에 공식 경로로 같은 자료를 조회해도 증거는 한 건이고 최초 획득 출처를 보존한다."""
    offer(session, "haewon", "o-1", "E15")
    first = next(e for e in session.public_state()["evidence"] if e["id"] == "E15")["acquired"]
    count = sum(1 for e in session.public_state()["evidence"] if e["id"] == "E15")
    assert count == 1 and first["method"] == "voluntary_disclosure"
