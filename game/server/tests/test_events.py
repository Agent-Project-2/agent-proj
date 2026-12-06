"""#61 4절 서버 이벤트(`GameEvent`)와 이벤트 커서, 5-1 저장본 형식 3."""

import re

import pytest
from app.game.session import (
    SNAPSHOT_VERSION,
    CursorError,
    GameSession,
    SnapshotError,
    new_event_id,
)

EVENT_ID = re.compile(r"ev-[0-9a-f]{12}")


def request(session, request_id, action, **extra):
    return {"sessionId": session.session_id, "requestId": request_id, "action": action, **extra}


def reply(context):
    return "그날 일은 기억나지 않습니다."


@pytest.fixture
def session(case):
    return GameSession.new(case, "s-1")


def server_events(session):
    return session.event_page("investigator", 0, 200)["events"]


def test_real_event_id_is_random_and_unrelated_to_sequence():
    ids = {new_event_id("s-1", 1) for _ in range(20)}
    assert len(ids) == 20 and all(EVENT_ID.fullmatch(value) for value in ids)


def test_server_events_follow_contract_and_sequence(session, contract):
    session.act(request(session, "r-1", {"type": "inspect", "objectId": "poster"}))
    session.act(request(session, "r-2", {"type": "travel", "locationId": "office"}))
    session.act(request(session, "r-3", {"type": "inspect", "objectId": "scene-report"}))
    events = server_events(session)
    for event in events:
        contract(event, "GameEvent")
        assert EVENT_ID.fullmatch(event["eventId"]) and event["recordedAt"].endswith("Z")
    assert [event["sequence"] for event in events] == list(range(1, len(events) + 1))
    assert len({event["eventId"] for event in events}) == len(events)
    assert [event["type"] for event in events] == [
        "evidence_acquired",
        "player_action_applied",
        "player_action_applied",
        "player_action_applied",
        "evidence_acquired",
    ]


def test_public_summary_shares_ids_with_server_events(session):
    session.act(request(session, "r-1", {"type": "travel", "locationId": "office"}))
    public = [event["eventId"] for event in session.public_state()["events"]]
    server = [event["eventId"] for event in server_events(session)]
    assert public == server[:2]
    # 공개 요약은 계약 PublicSession 형식 그대로다. 순번·기록 시각·payload는 내보내지 않는다.
    assert not {"sequence", "recordedAt", "payload"} & set(session.public_state()["events"][-1])


def test_inspection_chains_evidence_event_to_action(session):
    session.act(request(session, "r-1", {"type": "travel", "locationId": "office"}))
    result = session.act(request(session, "r-2", {"type": "inspect", "objectId": "scene-report"}))
    action, acquired = server_events(session)[-2:]
    assert action["eventId"] == result["eventId"]
    assert action["payload"] == {"action": {"type": "inspect", "objectId": "scene-report"}}
    assert acquired["type"] == "evidence_acquired"
    assert acquired["requestId"] == action["requestId"] == "r-2"
    assert acquired["causationEventId"] == action["eventId"]
    assert acquired["payload"]["evidenceId"] == "E02"
    assert acquired["payload"]["acquisition"]["eventId"] == action["eventId"]


def test_arrival_evidence_is_server_created(session):
    [first] = server_events(session)
    assert first["eventId"] == session.public_state()["events"][0]["eventId"]
    assert (first["requestId"], first["causationEventId"]) == (None, None)
    assert first["payload"]["acquisition"]["method"] == "dispatch"


def test_replay_rejection_and_failure_add_no_events(session):
    action = {"type": "travel", "locationId": "cafe"}
    session.act(request(session, "r-1", action))
    latest = session.latest_sequence
    session.act(request(session, "r-1", action))
    session.act(request(session, "r-2", {"type": "inspect", "objectId": "clock"}))
    session.act(request(session, "r-3", action, expectedStateVersion=0))
    question = {"type": "question", "npcId": "harin", "text": "안녕하세요"}
    failed = session.act(request(session, "r-4", question), lambda context: None)
    assert failed["status"] == "failed"
    session.act(request(session, "r-5", {"type": "travel", "locationId": "cafe"}))
    assert session.latest_sequence == latest


def test_deduction_event_is_investigator_only(session):
    claims = [{"claimType": "culprit", "valueId": "harin", "basisRefs": []}]
    result = session.act(request(session, "r-1", {"type": "submit_deduction", "claims": claims}))
    [decided] = server_events(session)[-1:]
    assert decided["type"] == "deduction_decided"
    assert decided["payload"] == {"verdictId": result["verdict"]["verdictId"]}
    assert decided["requestId"] == "r-1"
    harin = session.event_page("harin", 0)
    assert harin["events"] == [] and harin["scannedThroughSequence"] == session.latest_sequence


def test_npcs_observe_only_actions_at_their_location(session):
    """#61 7절: NPC는 자기 위치에서 일어난 조사관 행동만 본다. 증거 획득은 조사관만 본다."""
    session.act(request(session, "r-1", {"type": "inspect", "objectId": "poster"}))
    session.act(request(session, "r-2", {"type": "travel", "locationId": "cafe"}))
    session.act(
        request(session, "r-3", {"type": "question", "npcId": "harin", "text": "네"}), reply
    )

    def seen(viewer):
        return [event["requestId"] for event in session.event_page(viewer, 0)["events"]]

    assert seen("dohyeon") == ["r-1"]
    assert seen("harin") == ["r-2", "r-3"]
    assert seen("seoyun") == []
    assert seen("investigator") == [None, "r-1", "r-2", "r-3"]


def test_cursor_page_stops_at_last_returned_event(session):
    for index, place in enumerate(("cafe", "office", "archive")):
        session.act(request(session, f"r-{index}", {"type": "travel", "locationId": place}))
    page = session.event_page("investigator", 0, 2)
    assert [event["sequence"] for event in page["events"]] == [1, 2]
    assert (page["scannedThroughSequence"], page["hasMore"]) == (2, True)
    rest = session.event_page("investigator", page["scannedThroughSequence"], 2)
    assert [event["sequence"] for event in rest["events"]] == [3, 4]
    assert (rest["lastDeliveredSequence"], rest["hasMore"], rest["latestSequence"]) == (4, False, 4)


def test_cursor_read_does_not_change_public_state(session):
    before = session.to_snapshot()
    session.event_page("harin", 0)
    assert session.to_snapshot() == before


@pytest.mark.parametrize(
    ("viewer", "after", "limit", "code"),
    [
        ("investigator", 2, 50, "STALE_STATE"),
        ("investigator", -1, 50, "INVALID_REQUEST"),
        ("investigator", True, 50, "INVALID_REQUEST"),
        ("investigator", 0, 0, "INVALID_REQUEST"),
        ("investigator", 0, 201, "INVALID_REQUEST"),
        ("investigator", "0", 50, "INVALID_REQUEST"),
        ("ghost", 0, 50, "FORBIDDEN"),
    ],
)
def test_cursor_rejects_bad_requests(session, viewer, after, limit, code):
    with pytest.raises(CursorError) as raised:
        session.event_page(viewer, after, limit)
    assert raised.value.code == code


def test_snapshot_keeps_server_events_and_rejects_older_versions(case, session):
    session.act(request(session, "r-1", {"type": "travel", "locationId": "cafe"}))
    snapshot = session.to_snapshot()
    assert snapshot["snapshotVersion"] == SNAPSHOT_VERSION == 3
    restored = GameSession.from_snapshot(case, snapshot)
    assert server_events(restored) == server_events(session)
    restored.act(request(restored, "r-2", {"type": "travel", "locationId": "office"}))
    assert restored.latest_sequence == session.latest_sequence + 1
    with pytest.raises(SnapshotError):
        GameSession.from_snapshot(case, {**snapshot, "snapshotVersion": 2})
