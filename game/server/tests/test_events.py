"""#61 4절 서버 이벤트(`GameEvent`, #78 확정 필드)와 공개 범위·이벤트 커서, 5-1 저장본 형식 3."""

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


def test_public_summary_shares_ids_with_server_events(session, contract):
    session.act(request(session, "r-1", {"type": "travel", "locationId": "office"}))
    state = session.public_state()
    public = [event["eventId"] for event in state["events"]]
    server = [event["eventId"] for event in server_events(session)]
    assert public == server[:2]
    # #61 4-2·#78: 공개 요약은 PublicEventSummary의 여섯 필드만 둔다.
    contract(state, "VersionedPublicSession")
    assert state["contractVersion"] == 1
    assert [set(event) for event in state["events"]] == [
        {"eventId", "type", "gameMinute", "locationId", "sourceId", "text"}
    ] * 2
    assert [event["type"] for event in state["events"]] == ["arrival", "travelled"]


def test_server_event_has_confirmed_envelope_fields(session):
    """#78 확정 계약: actorId·locationId·visibility·summary를 갖는다."""
    session.act(request(session, "r-1", {"type": "travel", "locationId": "cafe"}))
    arrival, travelled = server_events(session)
    assert (arrival["actorId"], arrival["visibility"]) == ("server", {"kind": "investigator"})
    assert arrival["summary"] == "태석의 자백서 확보"
    assert travelled["actorId"] == "investigator"
    assert travelled["locationId"] == "cafe"
    assert travelled["visibility"] == {"kind": "npc", "npcIds": ["haewon"]}
    assert travelled["summary"] == "조사관이 해원의 카페에 도착했다."


def gather_at(session, location_id, *npc_ids):
    """같은 장소에 NPC가 둘 이상 있는 상황을 만든다. CASE 01 일정은 장소마다 한 명이다."""
    placements = session.resident_placements()
    for npc_id in npc_ids:
        placements[npc_id] = {**placements[npc_id], "locationId": location_id}
    session.resident_placements = lambda: {key: dict(value) for key, value in placements.items()}


def test_interview_details_reach_only_the_target_npc(session, contract):
    """같은 장소의 다른 NPC에게 질문 내용이나 제시한 증거 ID를 넘기지 않는다(#104 A 리뷰)."""
    gather_at(session, "cafe", "yeojin")
    session.act(request(session, "r-1", {"type": "travel", "locationId": "cafe"}))
    question = {"type": "question", "npcId": "haewon", "text": "어제 저녁에 어디 계셨나요?"}
    session.act(request(session, "r-2", question), reply)
    presented = {"type": "present_evidence", "npcId": "haewon", "evidenceId": "E01"}
    session.act(request(session, "r-3", presented), reply)
    session.act(request(session, "r-4", {"type": "end_interview", "npcId": "haewon"}))

    def page(viewer):
        return session.event_page(viewer, 0)["events"]

    bystander = page("yeojin")
    # 다른 NPC는 같은 장소로 온 이동만 본다.
    assert [event["requestId"] for event in bystander] == ["r-1"]
    assert bystander[0]["visibility"] == {"kind": "npc", "npcIds": ["yeojin", "haewon"]}
    assert "어제 저녁" not in str(bystander) and "E01" not in str(bystander)
    target = page("haewon")
    assert [event["requestId"] for event in target] == ["r-1", "r-2", "r-3", "r-4"]
    for event in target[1:]:
        assert event["visibility"] == {"kind": "npc", "npcIds": ["haewon"]}
        contract(event, "GameEvent")
    assert target[1]["payload"]["action"]["text"] == question["text"]
    assert target[2]["payload"]["action"]["evidenceId"] == "E01"
    # NPC에게 넘기는 요약에도 질문 본문·증거 ID를 넣지 않는다.
    assert [event["summary"] for event in target[1:]] == [
        "조사관이 윤해원에게 질문했다.",
        "조사관이 윤해원에게 증거를 제시했다.",
        "조사관이 윤해원과의 면담을 마쳤다.",
    ]
    # 조사관은 자신이 행동 주체인 이벤트를 모두 본다.
    assert [event["requestId"] for event in page("investigator")] == [
        None,
        "r-1",
        "r-2",
        "r-3",
        "r-4",
    ]


def test_bystander_does_not_learn_evidence_from_inspection(session):
    """조사 행동은 같은 장소 NPC가 보지만 증거 확보는 조사관만 본다. 요약에도 확보 사실을 넣지 않는다."""
    gather_at(session, "office", "taeseok")
    session.act(request(session, "r-1", {"type": "travel", "locationId": "office"}))
    session.act(request(session, "r-2", {"type": "inspect", "objectId": "scene-report"}))
    seen = session.event_page("taeseok", 0)["events"]
    assert [event["type"] for event in seen] == ["player_action_applied"] * 2
    assert seen[1]["summary"] == "조사관이 현장 조사표를 살펴봤다."
    assert "E02" not in str(seen) and "확보" not in str(seen)
    acquired = server_events(session)[-1]
    assert (acquired["type"], acquired["visibility"]) == (
        "evidence_acquired",
        {"kind": "investigator"},
    )
    # 조사관 화면의 공개 요약은 확보 사실을 그대로 보여 준다.
    assert session.public_state()["events"][-1]["text"].endswith("확보")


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
    question = {"type": "question", "npcId": "haewon", "text": "안녕하세요"}
    failed = session.act(request(session, "r-4", question), lambda context: None)
    assert failed["status"] == "failed"
    session.act(request(session, "r-5", {"type": "travel", "locationId": "cafe"}))
    assert session.latest_sequence == latest


def test_deduction_event_is_investigator_only(session):
    claims = [{"claimType": "culprit", "valueId": "haewon", "basisRefs": []}]
    result = session.act(request(session, "r-1", {"type": "submit_deduction", "claims": claims}))
    [decided] = server_events(session)[-1:]
    assert decided["type"] == "deduction_decided"
    assert decided["payload"] == {"verdictId": result["verdict"]["verdictId"]}
    assert decided["requestId"] == "r-1"
    haewon = session.event_page("haewon", 0)
    assert haewon["events"] == [] and haewon["scannedThroughSequence"] == session.latest_sequence


def test_npcs_observe_only_actions_at_their_location(session):
    """#61 7절: NPC는 자기 위치에서 일어난 조사관 행동만 본다. 증거 획득은 조사관만 본다."""
    session.act(request(session, "r-1", {"type": "inspect", "objectId": "poster"}))
    session.act(request(session, "r-2", {"type": "travel", "locationId": "cafe"}))
    session.act(
        request(session, "r-3", {"type": "question", "npcId": "haewon", "text": "네"}), reply
    )

    def seen(viewer):
        return [event["requestId"] for event in session.event_page(viewer, 0)["events"]]

    assert seen("taeseok") == ["r-1"]
    assert seen("haewon") == ["r-2", "r-3"]
    assert seen("yeojin") == []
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
    session.event_page("haewon", 0)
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
