"""#6 현장 조사·증거 획득·추가 단서 해금(TodoList 2-1·2-2)."""

import copy
import json
from itertools import count

import pytest
from app.game.case_data import DATA_DIR, CaseDataError, parse_case
from app.game.session import GameSession

CASE_FILE = DATA_DIR / "case-01.json"


@pytest.fixture
def session(case):
    return GameSession.new(case, "s-1")


@pytest.fixture
def act(session, contract):
    """요청 ID를 자동으로 붙여 행동을 실행하고 결과를 계약으로 확인한다."""
    ids = count(1)

    def run(action_type, target):
        field = "locationId" if action_type == "travel" else "objectId"
        payload = {
            "sessionId": session.session_id,
            "requestId": f"r-{next(ids)}",
            "action": {"type": action_type, field: target},
        }
        result = session.act(payload)
        contract(result, "ActionResult")
        return result

    return run


def evidence(session):
    return {item["id"]: item for item in session.public_state()["evidence"]}


def visible(session):
    place = next(p for p in session.public_state()["places"] if p["id"] == session.location_id)
    return [obj["id"] for obj in place["objects"]]


def test_site_inspection_acquires_evidence_with_route(act, session, contract):
    act("travel", "office")
    result = act("inspect", "scene-report")

    assert result["evidenceId"] == "E02"
    assert result["message"]
    acquired = evidence(session)["E02"]
    assert acquired["title"] == "초동 사망 조사 기록"
    assert acquired["acquired"] == {
        "eventId": result["eventId"],
        "sourceId": "scene-report",
        "locationId": "office",
        "gameMinute": 848,
        "method": "inspection",
    }
    assert session.public_state()["events"][-1]["text"].endswith("초동 사망 조사 기록 확보")
    contract(session.public_state(), "PublicSession")


def test_archive_records_use_official_record_method(act, session):
    act("travel", "archive")
    act("inspect", "call")
    assert evidence(session)["E04"]["acquired"]["method"] == "official_record"


def test_locked_clue_is_hidden_until_requirement_is_met(act, session):
    act("travel", "office")
    assert "tape" not in visible(session)
    before = (session.game_minute, session.state_version)
    assert act("inspect", "tape")["error"]["code"] == "UNAVAILABLE"
    assert (session.game_minute, session.state_version) == before

    act("inspect", "scene-report")
    assert "tape" in visible(session)
    assert act("inspect", "tape")["evidenceId"] == "E11"
    assert "E11" in evidence(session)


def test_alternative_requirements_unlock_protection_inquiry(act, session):
    act("travel", "archive")
    act("inspect", "old-file")
    assert "protection-inquiry" not in visible(session)
    act("inspect", "death-inquiry")
    assert "protection-inquiry" in visible(session)
    assert act("inspect", "protection-inquiry")["evidenceId"] == "E09"


def test_letter_archive_needs_both_case_file_and_threat_letter(act, session):
    act("travel", "archive")
    act("inspect", "old-file")
    assert "letter-copy" not in visible(session)
    act("travel", "office")
    act("inspect", "pass")
    act("inspect", "envelope")
    act("travel", "archive")
    assert "letter-copy" in visible(session)
    act("inspect", "letter-copy")
    assert "E08" in evidence(session)
    # E08로 보호기관 조회의 다른 조건도 열린다.
    assert "protection-inquiry" in visible(session)


def test_repeat_inspection_does_not_duplicate_evidence_or_time(act, session):
    act("travel", "office")
    first = act("inspect", "pass")
    state = (session.game_minute, session.state_version, len(evidence(session)))
    again = act("inspect", "pass")
    assert again["evidenceId"] == "E03" and "eventId" not in again
    assert (session.game_minute, session.state_version, len(evidence(session))) == state
    assert evidence(session)["E03"]["acquired"]["eventId"] == first["eventId"]


def test_same_evidence_from_another_route_keeps_first_acquisition(act, session):
    act("travel", "clinic")
    act("inspect", "duty")
    first = copy.deepcopy(evidence(session)["E05"])

    act("travel", "archive")
    act("inspect", "call")
    result = act("inspect", "clinic-copy")
    assert result["evidenceId"] == "E05"
    assert evidence(session)["E05"] == first
    assert [item for item in session.public_state()["evidence"] if item["id"] == "E05"] == [first]
    assert not session.public_state()["events"][-1]["text"].endswith("확보")


def test_dispatch_file_rereads_initial_confession(act, session):
    result = act("inspect", "dispatch")
    assert result["evidenceId"] == "E01"
    assert evidence(session)["E01"]["acquired"]["method"] == "dispatch"


def test_replayed_inspection_does_not_acquire_twice(session):
    payload = {
        "sessionId": "s-1",
        "requestId": "r-1",
        "action": {"type": "travel", "locationId": "archive"},
    }
    session.act(payload)
    inspect = {**payload, "requestId": "r-2", "action": {"type": "inspect", "objectId": "call"}}
    first = session.act(inspect)
    again = session.act(inspect)
    assert again == {**first, "replayed": True}
    assert len(evidence(session)) == 2


def test_uncooperative_official_route_reaches_true_evidence(act, session):
    """모든 NPC가 비협조해도(응답기 없이) 공식 경로로 True 판정 근거를 모은다."""
    route = [
        ("travel", "office"),
        ("inspect", "scene-report"),
        ("inspect", "pass"),
        ("inspect", "tape"),
        ("travel", "archive"),
        ("inspect", "call"),
        ("inspect", "death-inquiry"),
        ("inspect", "old-file"),
        ("inspect", "protection-inquiry"),
        ("inspect", "forensic-reply"),
        ("inspect", "clinic-copy"),
    ]
    for action_type, target in route:
        assert act(action_type, target)["status"] == "accepted"
    expected = {"E01", "E02", "E03", "E04", "E05", "E06", "E07", "E09", "E11", "E12"}
    assert set(evidence(session)) == expected


def test_public_state_hides_case_only_fields_and_unacquired_evidence(act, session, case):
    act("travel", "archive")
    public = session.public_state()
    text = json.dumps(public, ensure_ascii=False)
    for item_id, item in case.evidence.items():
        if item_id != "E01":
            assert item["detail"] not in text
            assert item["title"] not in text
    for place in public["places"]:
        for obj in place["objects"]:
            assert set(obj) == {"id", "label", "x", "y", "inspected"}


def test_snapshot_restores_evidence_and_unlocks(act, session, case):
    act("travel", "office")
    act("inspect", "scene-report")
    restored = GameSession.from_snapshot(case, session.to_snapshot())
    assert restored.public_state() == session.public_state()
    assert "tape" in visible(restored)


def load_raw():
    return json.loads(CASE_FILE.read_text(encoding="utf-8"))


def office_object(raw, object_id):
    office = next(place for place in raw["places"] if place["id"] == "office")
    return next(obj for obj in office["objects"] if obj["id"] == object_id)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda obj: obj.update(evidenceId="E99"), "정의되지 않은 증거"),
        (lambda obj: obj.update(method="rumor"), "획득 방식"),
        (lambda obj: obj.pop("method"), "획득 방식"),
        (lambda obj: obj.update(requires=["E99"]), "해금 증거"),
        (lambda obj: obj.update(requires=["E11"]), "자기 증거"),
        (lambda obj: obj.update(requiresAny=[]), "requiresAny"),
        (lambda obj: obj.update(requiresAny=[["E11"]]), "자기 증거"),
    ],
)
def test_invalid_object_evidence_data_is_rejected(change, message):
    raw = load_raw()
    change(office_object(raw, "tape"))
    with pytest.raises(CaseDataError, match=message):
        parse_case(raw)


def test_plain_object_cannot_declare_method():
    raw = load_raw()
    raw["places"][0]["objects"][0]["method"] = "inspection"
    with pytest.raises(CaseDataError, match="획득 방식"):
        parse_case(raw)


# --- #73 E09 두 발췌 ---

E09_EXAMPLE = DATA_DIR.parents[4] / "shared/contracts/npc/examples/e09-disclosure.json"


def test_e09_matches_agreed_fragments():
    """#73 합의: 제목은 신원을 드러내지 않는 '보호기관 한정 회신', 본문은 계약 예시의 두 발췌다."""
    agreed = json.loads(E09_EXAMPLE.read_text(encoding="utf-8"))["evidence"]
    raw = load_raw()["evidence"]["E09"]
    assert raw["title"] == agreed["title"]
    assert raw["fragments"] == agreed["fragments"]
    assert "이선우" not in raw["title"] and "선우" not in raw["title"]


@pytest.mark.parametrize(
    ("fragments", "message"),
    [
        ({}, "발췌"),
        ({"e09 bad": "문구"}, "발췌"),
        ({"e09-protection": ""}, "발췌"),
        ({"e09-protection": "다른 문구"}, "본문"),
    ],
)
def test_broken_fragments_are_refused(fragments, message):
    raw = load_raw()
    raw["evidence"]["E09"]["fragments"] = fragments
    with pytest.raises(CaseDataError, match=message):
        parse_case(raw)
