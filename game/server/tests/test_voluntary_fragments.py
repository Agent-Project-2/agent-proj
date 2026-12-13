"""#6 TodoList 2-1: E09 발췌별 자발적 제공(#16 A 답변 1번 안).

선우가 E09를 건네면 한 번에 아직 확보하지 않은 발췌 하나를 좁은 자료부터(`e09-protection` →
`e09-identity`) 확보한다. 더 줄지는 A의 NPC 판단이다. 공식 조회는 빠진 발췌를 모두 채우고, 증거는 한
건이며 본문에는 확보한 발췌만 보인다.
"""

import pytest
from app.game.session import GameSession
from app.mcp.game_tools import Principal, call_game_tool

SID = "s-e09"
PROTECTION = "e09-protection"
IDENTITY = "e09-identity"
# 기록관 공식 조회(protection-inquiry)는 E07과 E06이 있으면 열린다.
TO_LOOKUP = [
    ("travel", "archive"),
    ("inspect", "old-file"),
    ("inspect", "death-inquiry"),
]


def act(session, request_id, kind, target):
    field = "locationId" if kind == "travel" else "objectId"
    request = {"sessionId": SID, "requestId": request_id, "action": {"type": kind, field: target}}
    result = session.act(request)
    assert result["status"] == "accepted", result
    return result


def offer(session, request_id, npc_id="seonwoo", contract=None, causation=None):
    causation = causation or session.event_page(npc_id, 0, 200)["events"][-1]["eventId"]
    call = {
        "name": "request_npc_action",
        "arguments": {
            "sessionId": SID,
            "requestId": request_id,
            "causationEventId": causation,
            "action": {"type": "offer_evidence", "evidenceId": "E09"},
        },
    }
    if contract is not None:
        contract(call, "Call", schema="mcp")
    return call_game_tool(session, Principal.npc(npc_id), call)["outcome"]["value"]


def e09(session):
    return next((e for e in session.public_state()["evidence"] if e["id"] == "E09"), None)


@pytest.fixture
def session(case):
    """조사관이 선우가 있는 진료소에 도착한 세션."""
    session = GameSession.new(case, SID)
    act(session, "t-clinic", "travel", "clinic")
    return session


def test_first_offer_gives_only_the_narrow_fragment(session, case, contract):
    assert "E09" in session.offerable_evidence("seonwoo")
    version = session.state_version
    result = offer(session, "o-1", contract=contract)
    assert result["status"] == "accepted"
    assert session.state_version == version + 1

    public = session.public_state()
    contract(public, "PublicSession")
    item = e09(session)
    assert item["acquired"]["method"] == "voluntary_disclosure"
    assert item["acquired"]["sourceId"] == "seonwoo"
    fragments = case.evidence["E09"]["fragments"]
    # 수첩·증거 화면의 본문에는 확보한 발췌만 보인다. 동일인 확인 문구는 아직 없다.
    assert item["detail"] == fragments[PROTECTION]
    assert fragments[IDENTITY] not in item["detail"]
    assert session.acquired_fragments() == {"E09": frozenset({PROTECTION})}
    assert sum(1 for r in session.notebook_records() if r["id"] == "evidence.E09") == 1
    for event in session.event_page("investigator", 0, 200)["events"]:
        contract(event, "GameEvent")


def test_second_offer_adds_identity_and_keeps_first_source(session, case):
    first = offer(session, "o-1")
    acquired = e09(session)["acquired"]
    version = session.state_version
    second = offer(session, "o-2")
    assert second["status"] == "accepted" and second["eventId"] != first["eventId"]
    assert session.state_version == version + 1
    item = e09(session)
    assert item["acquired"] == acquired
    assert item["detail"] == case.evidence["E09"]["detail"]
    assert session.acquired_fragments() == {"E09": frozenset({PROTECTION, IDENTITY})}
    assert session.public_state()["events"][-1]["text"].endswith("발췌 추가 확보")
    # 증거 획득 이벤트는 첫 확보에만 남는다(계약 payload에 발췌가 없어 추가 확보는 제공 이벤트로 남긴다).
    acquired_events = [
        e
        for e in session.event_page("investigator", 0, 200)["events"]
        if e["type"] == "evidence_acquired" and e["payload"]["evidenceId"] == "E09"
    ]
    assert len(acquired_events) == 1
    # 발췌를 모두 건넨 뒤에는 더 줄 것이 없다.
    assert "E09" not in session.offerable_evidence("seonwoo")
    before = session.public_state()
    assert offer(session, "o-3")["error"]["code"] == "UNAVAILABLE"
    assert session.public_state() == before


def test_replay_does_not_add_another_fragment(session):
    cause = session.event_page("seonwoo", 0, 200)["events"][-1]["eventId"]
    offer(session, "o-1", causation=cause)
    replay = offer(session, "o-1", causation=cause)
    assert replay["replayed"] is True
    assert session.acquired_fragments() == {"E09": frozenset({PROTECTION})}


def test_haewon_who_only_saw_part_cannot_offer_e09(session):
    """해원은 주요 부분만 사적으로 확인했다(사건 설계). 문서 보유자가 아니므로 건넬 수 없다."""
    act(session, "t-cafe", "travel", "cafe")
    assert offer(session, "o-h", npc_id="haewon")["error"]["code"] == "UNAVAILABLE"
    assert e09(session) is None


def test_official_lookup_fills_missing_fragments(session, case):
    offer(session, "o-1")
    acquired = e09(session)["acquired"]
    for index, (kind, target) in enumerate(TO_LOOKUP):
        act(session, f"r-{index}", kind, target)
    result = act(session, "r-lookup", "inspect", "protection-inquiry")
    assert result["evidenceId"] == "E09"
    item = e09(session)
    assert item["acquired"] == acquired
    assert item["detail"] == case.evidence["E09"]["detail"]
    assert session.acquired_fragments() == {"E09": frozenset({PROTECTION, IDENTITY})}
    assert session.public_state()["events"][-1]["text"].endswith("발췌 추가 확보")
    assert "E09" not in session.offerable_evidence("seonwoo")


def test_official_lookup_first_gives_both_fragments(session, case):
    for index, (kind, target) in enumerate(TO_LOOKUP):
        act(session, f"r-{index}", kind, target)
    act(session, "r-lookup", "inspect", "protection-inquiry")
    assert session.acquired_fragments() == {"E09": frozenset({PROTECTION, IDENTITY})}
    assert e09(session)["detail"] == case.evidence["E09"]["detail"]
    act(session, "t-back", "travel", "clinic")
    assert offer(session, "o-1")["error"]["code"] == "UNAVAILABLE"


def test_partial_fragment_survives_snapshot(session, case):
    offer(session, "o-1")
    restored = GameSession.from_snapshot(case, session.to_snapshot())
    assert restored.acquired_fragments() == {"E09": frozenset({PROTECTION})}
    assert e09(restored)["detail"] == case.evidence["E09"]["fragments"][PROTECTION]
    assert restored.offerable_evidence("seonwoo") == session.offerable_evidence("seonwoo")
