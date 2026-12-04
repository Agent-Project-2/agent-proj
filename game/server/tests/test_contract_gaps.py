"""서버·계약 차이(shared/contracts/game/server-contract-gaps.md)의 B 항목 반영.

- 1-2: 중복 처리 키에 행동 주체를 넣는다. 저장본 형식 2, 형식 1은 조사관 기록으로 옮겨 읽는다.
- 1-5: 응답기 장애 `failed` 결과에 `application: "not_sent"`를 넣는다.
- 2-8: 증거의 사건·기록 시각을 계약 TimePoint로 관리하고 EvidenceRecord로 낸다.
"""

import copy
import json

import pytest
from app.game.case_data import DATA_DIR, CaseDataError, parse_case, time_order
from app.game.session import SNAPSHOT_VERSION, GameSession


@pytest.fixture
def session(case):
    return GameSession.new(case, "s-1")


def request(request_id, action):
    return {"sessionId": "s-1", "requestId": request_id, "action": action}


TRAVEL = {"type": "travel", "locationId": "office"}
CAFE = {"type": "travel", "locationId": "cafe"}


# ---------- 1-2 행동 주체별 중복 처리 ----------


def test_same_request_id_is_independent_per_actor(session):
    first = session.act(request("shared-id", TRAVEL))
    assert first["status"] == "accepted"
    # 다른 주체의 같은 ID는 충돌이나 재전송이 아니라 새 요청이다.
    other = session.act(request("shared-id", CAFE), actor="npc:harin")
    assert other["status"] == "accepted"
    assert "replayed" not in other
    # 같은 주체 안에서는 기존 규칙(재전송·충돌)이 그대로다.
    assert session.act(request("shared-id", TRAVEL))["replayed"] is True
    assert session.act(request("shared-id", CAFE))["error"]["code"] == "REQUEST_CONFLICT"


def test_record_requests_share_actor_scope_with_actions(session):
    session.act(request("same", TRAVEL))
    receipt = session.add_record(
        {
            "sessionId": "s-1",
            "requestId": "same",
            "causationEventId": "ev-1",
            "record": {
                "kind": "inference",
                "summary": "메모",
                "basisRefs": [{"type": "evidence", "id": "E01"}],
            },
        }
    )
    # 같은 조사관이 같은 ID를 다른 작업에 쓰면 충돌이다(spec-proposals 2. 업무 키).
    assert receipt["error"]["code"] == "REQUEST_CONFLICT"


def test_snapshot_version_two_keeps_actor_receipts(case, session):
    session.act(request("a-1", TRAVEL))
    session.act(request("a-1", CAFE), actor="npc:harin")
    snapshot = session.to_snapshot()
    assert snapshot["snapshotVersion"] == SNAPSHOT_VERSION == 2
    assert set(snapshot["state"]["receipts"]) == {"investigator", "npc:harin"}
    restored = GameSession.from_snapshot(case, snapshot)
    assert restored.act(request("a-1", TRAVEL))["replayed"] is True
    assert restored.act(request("a-1", CAFE), actor="npc:harin")["replayed"] is True


def test_version_one_snapshot_is_migrated_to_investigator(case, session):
    """PR #53 이후 저장된 형식 1 세션도 이어서 쓰고, 기존 요청 재전송이 그대로 재생된다."""
    first = session.act(request("old-1", TRAVEL))
    snapshot = session.to_snapshot()
    snapshot["snapshotVersion"] = 1
    snapshot["state"]["receipts"] = snapshot["state"]["receipts"]["investigator"]
    restored = GameSession.from_snapshot(case, snapshot)
    assert restored.act(request("old-1", TRAVEL)) == {**first, "replayed": True}
    assert restored.to_snapshot()["snapshotVersion"] == 2


# ---------- 1-5 적용 전 실패 표시 ----------


def test_responder_failure_is_marked_not_sent(session, contract):
    session.act(request("go", {"type": "travel", "locationId": "square"}))
    action = {"type": "question", "npcId": "dohyeon", "text": "어제 어디 있었나요?"}
    result = session.act(request("ask", action), responder=None)
    contract(result, "ActionResult")
    assert result["application"] == "not_sent"
    # 적용 전 실패이므로 같은 ID·같은 입력으로 재시도할 수 있다.
    retry = session.act(request("ask", action), responder=lambda context: "대답")
    assert retry["status"] == "accepted"


# ---------- 2-8 구조화된 증거 시각 ----------


def test_every_evidence_has_contract_time_point(case, contract):
    for evidence_id, item in case.evidence.items():
        contract(dict(item["eventAt"]), "TimePoint", schema="core")
        if "recordedAt" in item:
            contract(dict(item["recordedAt"]), "TimePoint", schema="core")


def test_evidence_records_follow_contract_and_order_times(session, contract):
    for index, target in enumerate(["call"]):
        session.act(request(f"t-{index}", {"type": "travel", "locationId": "archive"}))
        session.act(request(f"i-{index}", {"type": "inspect", "objectId": target}))
    records = {record["view"]["id"]: record for record in session.evidence_records()}
    for record in records.values():
        contract(record, "EvidenceRecord")
    assert set(records) == {"E01", "E04"}
    # 자백서가 주장한 18시는 19시 통화보다 앞선다. 서버가 순서를 비교할 수 있다.
    assert time_order(records["E01"]["eventTime"]) < time_order(records["E04"]["eventTime"])
    # 자백서는 다음 날 오전에 접수됐다.
    assert time_order(records["E01"]["recordedTime"]) > time_order(records["E04"]["eventTime"])


def test_past_records_are_labels_without_order(case):
    assert case.evidence["E07"]["eventAt"]["kind"] == "label"
    assert time_order(case.evidence["E07"]["eventAt"]) is None


def test_public_state_does_not_expose_structured_times(session):
    text = json.dumps(session.public_state(), ensure_ascii=False)
    assert "eventAt" not in text
    assert "dayOffset" not in text


@pytest.mark.parametrize(
    "point",
    [
        None,
        {"kind": "day", "dayOffset": -1, "minute": 1440},
        {"kind": "range", "dayOffset": -1, "fromMinute": 1200, "toMinute": 1100},
        {"kind": "label", "label": "  "},
        {"kind": "day", "dayOffset": True, "minute": 10},
        {"kind": "moment", "minute": 10},
    ],
)
def test_invalid_time_points_are_refused(point):
    raw = json.loads((DATA_DIR / "case-01.json").read_text(encoding="utf-8"))
    broken = copy.deepcopy(raw)
    broken["evidence"]["E04"]["eventAt"] = point
    with pytest.raises(CaseDataError, match="E04"):
        parse_case(broken)
