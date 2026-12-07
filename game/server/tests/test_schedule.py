import copy
import json

import pytest
from app.game.case_data import DATA_DIR, CaseDataError, parse_case
from app.game.schedule import placement_at
from app.game.session import GameSession


@pytest.fixture
def raw_case():
    return json.loads((DATA_DIR / "case-01.json").read_text(encoding="utf-8"))


@pytest.fixture
def moving_case(raw_case):
    """해원이 15:00~18:00에 광장으로 나오는 시험용 일정."""
    raw = copy.deepcopy(raw_case)
    haewon = next(npc for npc in raw["residents"] if npc["id"] == "haewon")
    haewon["schedule"] = [
        {"fromMinute": 0, "toMinute": 900, "locationId": "cafe", "activity": "주문을 적는 중"},
        {"fromMinute": 900, "toMinute": 1080, "locationId": "square", "activity": "장을 보는 중"},
        {"fromMinute": 1080, "toMinute": 1440, "locationId": "cafe", "activity": "정리하는 중"},
    ]
    raw["timeCosts"]["travel"] = 30
    return parse_case(raw)


def test_schedule_is_rule_based_and_repeats_daily(moving_case):
    haewon = moving_case.resident("haewon")
    assert placement_at(haewon, 899).location_id == "cafe"
    assert placement_at(haewon, 900).location_id == "square"
    assert placement_at(haewon, 1080).location_id == "cafe"
    assert placement_at(haewon, 1440 + 960).location_id == "square"


def test_time_passing_moves_residents_without_any_responder_call(moving_case):
    calls = []
    session = GameSession.new(moving_case, "s-1")

    def travel(request_id, location_id):
        session.act(
            {
                "sessionId": "s-1",
                "requestId": request_id,
                "action": {"type": "travel", "locationId": location_id},
            },
            lambda context: calls.append(context) or "응답",
        )

    travel("r-1", "office")
    travel("r-2", "archive")
    state = session.public_state()
    assert state["gameMinute"] == 900
    haewon = next(npc for npc in state["residents"] if npc["id"] == "haewon")
    assert (haewon["locationId"], haewon["activity"]) == ("square", "장을 보는 중")
    square = next(place for place in state["places"] if place["id"] == "square")
    assert square["residents"] == ["taeseok", "haewon"]
    assert calls == []


def test_interview_availability_follows_schedule(moving_case):
    session = GameSession.new(moving_case, "s-1")
    end = {"type": "end_interview", "npcId": "haewon"}
    early = session.act({"sessionId": "s-1", "requestId": "r-1", "action": end})
    assert early["error"]["code"] == "NOT_HERE"
    for request_id, location_id in (("r-2", "office"), ("r-3", "square")):
        session.act(
            {
                "sessionId": "s-1",
                "requestId": request_id,
                "action": {"type": "travel", "locationId": location_id},
            }
        )
    later = session.act({"sessionId": "s-1", "requestId": "r-4", "action": end})
    assert later["status"] == "accepted"


@pytest.mark.parametrize(
    "schedule",
    [
        [{"fromMinute": 0, "toMinute": 600, "locationId": "cafe", "activity": "a"}],
        [
            {"fromMinute": 0, "toMinute": 700, "locationId": "cafe", "activity": "a"},
            {"fromMinute": 600, "toMinute": 1440, "locationId": "cafe", "activity": "b"},
        ],
        [{"fromMinute": 0, "toMinute": 1440, "locationId": "harbor", "activity": "a"}],
    ],
)
def test_invalid_schedules_are_refused(raw_case, schedule):
    raw = copy.deepcopy(raw_case)
    raw["residents"][0]["schedule"] = schedule
    with pytest.raises(CaseDataError):
        parse_case(raw)


def test_case_01_data_is_valid_and_read_only(case):
    assert case.case_version == "case-01-draft-2"
    assert [place["id"] for place in case.places] == [
        "square",
        "office",
        "archive",
        "cafe",
        "clinic",
    ]
    with pytest.raises(TypeError):
        case.places[0]["id"] = "changed"
