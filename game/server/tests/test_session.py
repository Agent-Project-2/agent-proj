import re

import pytest
from app.game.session import GameSession


def request(session, request_id, action, **extra):
    return {"sessionId": session.session_id, "requestId": request_id, "action": action, **extra}


@pytest.fixture
def session(case):
    return GameSession.new(case, "s-1")


def test_new_session_matches_case_start(session, contract):
    state = session.public_state()
    contract(state, "PublicSession")
    assert (state["locationId"], state["gameMinute"]) == ("square", 840)
    assert [item["id"] for item in state["evidence"]] == ["E01"]
    assert state["evidence"][0]["acquired"] == {
        "eventId": state["events"][0]["eventId"],
        "sourceId": "dispatch",
        "locationId": "square",
        "gameMinute": 840,
        "method": "dispatch",
    }
    assert [event["type"] for event in state["events"]] == ["arrival"]
    assert len(state["places"]) == 5 and len(state["residents"]) == 4
    assert state["interviews"] == {}


def test_same_initial_conditions_for_new_sessions(case):
    def normalized(session_id):
        state = GameSession.new(case, session_id).public_state()
        state.pop("sessionId")
        # 이벤트 ID는 세션마다 다른 무작위 값이다(#61 4-1). 나머지 초기 조건은 같아야 한다.
        arrival = state["events"][0]["eventId"]
        assert re.fullmatch(r"ev-[0-9a-f]{12}", arrival)
        assert state["evidence"][0]["acquired"]["eventId"] == arrival
        state["events"][0]["eventId"] = state["evidence"][0]["acquired"]["eventId"] = "*"
        return state

    assert normalized("a") == normalized("b")


def test_public_state_lists_observable_residents_and_only_current_objects(session):
    state = session.public_state()
    residents = {npc["id"]: npc["locationId"] for npc in state["residents"]}
    assert residents == {
        "taeseok": "square",
        "yeojin": "archive",
        "haewon": "cafe",
        "seonwoo": "clinic",
    }
    places = {place["id"]: place for place in state["places"]}
    assert places["square"]["residents"] == ["taeseok"]
    assert places["office"]["residents"] == []
    assert [obj["id"] for obj in places["square"]["objects"]] == ["poster", "dispatch"]
    assert all(place["objects"] == [] for key, place in places.items() if key != "square")


def test_travel_advances_time_and_records_event(session, contract):
    result = session.act(request(session, "r-1", {"type": "travel", "locationId": "archive"}))
    contract({"result": result, "state": session.public_state()}, "ActionResponse")
    event_id = session.public_state()["events"][-1]["eventId"]
    assert result == {
        "requestId": "r-1",
        "status": "accepted",
        "eventId": event_id,
        "message": "마을 기록관에 도착했다.",
    }
    assert (session.location_id, session.game_minute, session.state_version) == ("archive", 845, 2)
    assert session.public_state()["events"][-1] == {
        "eventId": event_id,
        "type": "travelled",
        "locationId": "archive",
        "gameMinute": 845,
        "sourceId": "archive",
        "text": "마을 기록관에 도착했다.",
    }


def test_travel_to_current_place_or_unknown_place_changes_nothing(session):
    same = session.act(request(session, "r-1", {"type": "travel", "locationId": "square"}))
    unknown = session.act(request(session, "r-2", {"type": "travel", "locationId": "harbor"}))
    assert same["status"] == "accepted" and "eventId" not in same
    # 사건에 없는 장소는 허용 목록 밖 ID다(#61 1절). 형식 오류처럼 요청 기록에 남지 않는다.
    assert unknown == {
        "status": "rejected",
        "error": {"code": "INVALID_REQUEST", "message": "요청 내용을 확인해 주세요."},
    }
    assert (session.game_minute, len(session.public_state()["events"])) == (840, 1)
    retried = session.act(request(session, "r-2", {"type": "travel", "locationId": "cafe"}))
    assert retried["status"] == "accepted"


def test_unknown_target_is_invalid_before_session_check(session):
    """판정 순서 1(형식·허용 목록)이 2(세션)보다 앞선다."""
    result = session.act(
        {"sessionId": "other", "requestId": "r-1", "action": {"type": "travel", "locationId": "x"}}
    )
    assert result["error"]["code"] == "INVALID_REQUEST"


def test_inspect_object_once_and_reinspect_without_new_event(session):
    first = session.act(request(session, "r-1", {"type": "inspect", "objectId": "poster"}))
    again = session.act(request(session, "r-2", {"type": "inspect", "objectId": "poster"}))
    assert first["eventId"] == session.public_state()["events"][-1]["eventId"]
    assert first["title"] == "실종 전단"
    assert again["status"] == "accepted" and "eventId" not in again
    assert again["message"] == first["message"]
    assert session.game_minute == 843
    square = session.public_state()["places"][0]
    assert square["objects"][0] == {
        "id": "poster",
        "label": "실종 전단",
        "x": 17,
        "y": 55,
        "inspected": True,
    }


def test_inspect_open_object_at_other_place_is_not_here(session):
    result = session.act(request(session, "r-1", {"type": "inspect", "objectId": "clock"}))
    assert result["error"]["code"] == "NOT_HERE"
    assert (session.game_minute, session.state_version) == (840, 1)


def test_inspect_unknown_object_is_unavailable(session):
    result = session.act(request(session, "r-1", {"type": "inspect", "objectId": "nothing"}))
    assert result["error"]["code"] == "UNAVAILABLE"


def test_same_request_is_applied_once_and_replayed(session, contract):
    action = {"type": "travel", "locationId": "cafe"}
    first = session.act(request(session, "r-1", action))
    replay = session.act(request(session, "r-1", dict(action)))
    contract(replay, "ActionResult")
    assert replay == {**first, "replayed": True}
    assert session.game_minute == 845
    assert [event["type"] for event in session.public_state()["events"]] == ["arrival", "travelled"]


def test_rejection_is_replayed_and_conflict_is_detected(session):
    rejected = session.act(request(session, "r-1", {"type": "inspect", "objectId": "clock"}))
    replay = session.act(request(session, "r-1", {"type": "inspect", "objectId": "clock"}))
    conflict = session.act(request(session, "r-1", {"type": "travel", "locationId": "cafe"}))
    assert replay == {**rejected, "replayed": True}
    assert conflict["error"]["code"] == "REQUEST_CONFLICT"
    assert session.location_id == "square"


def test_text_whitespace_is_normalized_for_retries(session):
    responder_calls = []

    def respond(context):
        responder_calls.append(context)
        return "서류는 이미 냈습니다."

    action = {"type": "question", "npcId": "taeseok", "text": "  어제 몇 시에 계셨나요? "}
    first = session.act(request(session, "r-1", action), respond)
    again = session.act(
        request(session, "r-1", {**action, "text": "어제 몇 시에 계셨나요?"}), respond
    )
    assert again == {**first, "replayed": True}
    assert len(responder_calls) == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"sessionId": None, "requestId": "r-1", "action": {"type": "travel", "locationId": "cafe"}},
        {"requestId": "bad id", "action": {"type": "travel", "locationId": "cafe"}},
        {"requestId": "r-1", "action": {"type": "fly", "locationId": "cafe"}},
        {"requestId": "r-1", "action": {"type": "travel", "locationId": "cafe", "minute": 1}},
        {"requestId": "r-1", "action": {"type": "question", "npcId": "haewon", "text": "   "}},
        {"requestId": "r-1", "action": {"type": "question", "npcId": "haewon", "text": "가" * 241}},
        {"requestId": "r-1", "action": {"type": "travel", "locationId": "cafe"}, "x": 1},
        {
            "requestId": "r-1",
            "action": {"type": "travel", "locationId": "cafe"},
            "expectedStateVersion": True,
        },
        {"requestId": "r-1", "action": {"type": ["travel"], "locationId": "cafe"}},
        {"requestId": "r-1", "action": {"type": {"name": "travel"}, "locationId": "cafe"}},
        {"requestId": "r-1", "action": {"locationId": "cafe"}},
        {
            "requestId": "r-1",
            "action": {"type": "travel", "locationId": "cafe"},
            "expectedStateVersion": None,
        },
        {
            "requestId": "r-1",
            "action": {"type": "travel", "locationId": "cafe"},
            "expectedStateVersion": -1,
        },
    ],
)
def test_invalid_requests_are_rejected_without_state_change(session, payload):
    result = session.act({"sessionId": session.session_id, **payload})
    assert result["status"] == "rejected"
    assert result["error"]["code"] in {"INVALID_REQUEST", "SESSION_MISMATCH"}
    assert (session.game_minute, session.state_version) == (840, 1)


def test_rejected_null_state_version_does_not_block_valid_retry(session):
    action = {"type": "travel", "locationId": "cafe"}
    rejected = session.act(request(session, "r-1", action, expectedStateVersion=None))
    assert rejected["error"]["code"] == "INVALID_REQUEST"
    omitted = session.act(request(session, "r-1", action))
    assert omitted["status"] == "accepted" and session.state_version == 2


def test_other_session_id_is_rejected(session):
    result = session.act(
        {
            "sessionId": "other",
            "requestId": "r-1",
            "action": {"type": "travel", "locationId": "cafe"},
        }
    )
    assert result["error"]["code"] == "SESSION_MISMATCH"


def test_stale_state_is_stored_and_retried_with_new_id(session):
    """#76 합의: STALE_STATE도 요청 기록에 남긴다. 최신 상태로는 새 요청 ID를 쓴다."""
    action = {"type": "travel", "locationId": "cafe"}
    stale = session.act(request(session, "r-1", action, expectedStateVersion=0))
    assert stale["error"]["code"] == "STALE_STATE" and session.state_version == 1
    replay = session.act(request(session, "r-1", action, expectedStateVersion=0))
    assert replay == {**stale, "replayed": True}
    changed = session.act(request(session, "r-1", action, expectedStateVersion=1))
    assert changed["error"]["code"] == "REQUEST_CONFLICT"
    fresh = session.act(request(session, "r-2", action, expectedStateVersion=1))
    assert fresh["status"] == "accepted" and session.state_version == 2


def test_stale_state_is_checked_before_target_rules(session):
    """판정 순서 5(상태 전제)가 6·7(공개·위치)보다 앞선다."""
    action = {"type": "inspect", "objectId": "clock"}
    result = session.act(request(session, "r-1", action, expectedStateVersion=5))
    assert result["error"]["code"] == "STALE_STATE"


def test_interview_requires_resident_at_current_place(session):
    result = session.act(
        request(session, "r-1", {"type": "question", "npcId": "haewon", "text": "안녕하세요"}),
        lambda context: "어서 오세요.",
    )
    assert result["error"]["code"] == "NOT_HERE"
    unknown = session.act(request(session, "r-2", {"type": "end_interview", "npcId": "nobody"}))
    assert unknown["error"]["code"] == "INVALID_REQUEST"


def test_unacquired_evidence_is_checked_before_location(session):
    """판정 순서 6(공개·존재)이 7(위치)보다 앞선다. 다른 장소의 주민에게 미획득 증거를 제시한 경우."""
    action = {"type": "present_evidence", "npcId": "haewon", "evidenceId": "E04"}
    result = session.act(request(session, "r-1", action), lambda context: "네.")
    assert result["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"


def test_present_unacquired_evidence_is_rejected(session):
    for request_id, evidence_id in (("r-1", "E04"), ("r-2", "E99")):
        result = session.act(
            request(
                session,
                request_id,
                {"type": "present_evidence", "npcId": "taeseok", "evidenceId": evidence_id},
            ),
            lambda context: "모르는 서류입니다.",
        )
        assert result["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"


def test_interview_without_responder_fails_without_state_change(session):
    action = {"type": "question", "npcId": "taeseok", "text": "자백서를 쓰신 이유는요?"}
    failed = session.act(request(session, "r-1", action))
    assert failed["status"] == "failed"
    assert failed["error"]["code"] == "RESPONSE_UNAVAILABLE"
    broken = session.act(request(session, "r-1", action), lambda context: 1 / 0)
    assert broken["status"] == "failed"
    assert (session.game_minute, session.state_version) == (840, 1)
    retried = session.act(request(session, "r-1", action), lambda context: "적은 그대로입니다.")
    assert retried["status"] == "accepted"


def test_interview_passes_contract_context_and_records_testimony(session, contract):
    contexts = []

    def respond(context):
        contexts.append(context)
        return "그 자백서에 적은 그대로입니다."

    session.act(
        request(session, "r-1", {"type": "question", "npcId": "taeseok", "text": "몇 시?"}), respond
    )
    result = session.act(
        request(
            session, "r-2", {"type": "present_evidence", "npcId": "taeseok", "evidenceId": "E01"}
        ),
        respond,
    )
    for context in contexts:
        contract(context, "InterviewContext", "agent")
    assert contexts[0]["previousTurns"] == []
    assert contexts[1]["previousTurns"][0]["question"] == "몇 시?"
    assert contexts[1]["presentedEvidence"]["id"] == "E01"
    assert "acquired" not in contexts[1]["presentedEvidence"]
    assert result["status"] == "accepted" and session.game_minute == 844
    turns = session.public_state()["interviews"]["taeseok"]
    assert [turn["intent"] for turn in turns] == ["question", "present_evidence"]
    assert turns[1]["presentedEvidenceId"] == "E01"
    contract(session.public_state(), "PublicSession")


def test_interview_reply_is_projected_as_dialogue(session, contract):
    """#78 확정 계약: 서버가 공개 면담 응답에 displayKind를 붙인다. 진술 기록(2-6) 전에는 dialogue다."""

    def respond(context):
        return "  말씀드릴 게 없습니다.  "

    ask = request(session, "r-1", {"type": "question", "npcId": "taeseok", "text": "몇 시?"})
    result = session.act(ask, respond)
    contract(result, "VersionedActionResult")
    assert result["displayKind"] == "dialogue"
    assert result["message"] == "말씀드릴 게 없습니다."
    assert "statementId" not in result
    assert session.act(ask, respond) == {**result, "replayed": True}

    ended = session.act(request(session, "r-2", {"type": "end_interview", "npcId": "taeseok"}))
    assert "displayKind" not in ended


def test_end_interview_records_event(session):
    result = session.act(request(session, "r-1", {"type": "end_interview", "npcId": "taeseok"}))
    assert result["status"] == "accepted"
    assert session.public_state()["events"][-1]["type"] == "interview_ended"
    assert session.game_minute == 841


def test_snapshot_round_trip_keeps_receipts(case, session):
    session.act(request(session, "r-1", {"type": "travel", "locationId": "office"}))
    restored = GameSession.from_snapshot(case, session.to_snapshot())
    assert restored.public_state() == session.public_state()
    replay = restored.act(request(restored, "r-1", {"type": "travel", "locationId": "office"}))
    assert replay["replayed"] is True
    assert len(restored.public_state()["events"]) == 2
