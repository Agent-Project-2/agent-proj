"""서버·계약 차이(shared/contracts/game/server-contract-gaps.md)의 B 항목 반영.

- 1-2: 중복 처리 키에 행동 주체를 넣는다. 저장본 형식 2이고 형식 1은 변환하지 않고 거부한다(#76).
  같은 주체가 같은 ID를 HTTP와 MCP에 섞어 쓰면 입력이 같아도 REQUEST_CONFLICT다.
- 1-5: 응답기 장애 `failed` 결과에 `application: "not_sent"`를 넣는다.
- 2-8: 증거의 사건·기록 시각을 계약 TimePoint로 관리하고 EvidenceRecord로 낸다.
"""

import copy
import json

import pytest
from app.game.case_data import DATA_DIR, CaseDataError, parse_case, time_order
from app.game.session import SNAPSHOT_VERSION, GameSession, SnapshotError
from app.mcp.game_tools import Principal, call_game_tool
from conftest import stable_event_id

# 세션 s-1의 도착 이벤트 ID. 테스트는 이벤트 ID를 결정적으로 만든다(conftest).
ARRIVAL = stable_event_id("s-1", 1)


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
    other = session.act(request("shared-id", CAFE), actor="npc:haewon")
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
            "causationEventId": ARRIVAL,
            "record": {
                "kind": "inference",
                "summary": "메모",
                "basisRefs": [{"type": "evidence", "id": "E01"}],
            },
        }
    )
    # 같은 조사관이 같은 ID를 다른 작업에 쓰면 충돌이다(spec-proposals 2. 업무 키).
    assert receipt["error"]["code"] == "REQUEST_CONFLICT"


def test_snapshot_keeps_actor_receipts(case, session):
    session.act(request("a-1", TRAVEL))
    session.act(request("a-1", CAFE), actor="npc:haewon")
    snapshot = session.to_snapshot()
    assert snapshot["snapshotVersion"] == SNAPSHOT_VERSION == 3
    assert set(snapshot["state"]["receipts"]) == {"investigator", "npc:haewon"}
    restored = GameSession.from_snapshot(case, snapshot)
    assert restored.act(request("a-1", TRAVEL))["replayed"] is True
    assert restored.act(request("a-1", CAFE), actor="npc:haewon")["replayed"] is True


def test_version_one_snapshot_is_rejected(case, session):
    """#76 합의: 양측 모두 보존할 저장본이 없어 형식 1은 변환하지 않고 거부한다(#61 5-4)."""
    session.act(request("old-1", TRAVEL))
    snapshot = session.to_snapshot()
    snapshot["snapshotVersion"] = 1
    snapshot["state"]["receipts"] = snapshot["state"]["receipts"]["investigator"]
    with pytest.raises(SnapshotError):
        GameSession.from_snapshot(case, snapshot)


def present(session, request_id, path):
    """같은 증거 제시를 HTTP(act) 또는 MCP(call_game_tool) 경로로 보낸다."""
    action = {"type": "present_evidence", "npcId": "taeseok", "evidenceId": "E01"}
    if path == "http":
        return session.act(request(request_id, action), responder=lambda context: "대답")
    call = {
        "name": "present_evidence",
        "arguments": {"sessionId": "s-1", "requestId": request_id, **action},
    }
    del call["arguments"]["type"]
    result = call_game_tool(session, Principal.investigator(), call, lambda context: "대답")
    outcome = result["outcome"]
    return outcome["value"] if outcome["kind"] == "ok" else outcome


@pytest.mark.parametrize(("first", "second"), [("http", "mcp"), ("mcp", "http")])
def test_same_id_across_http_and_mcp_conflicts(session, first, second):
    """#61 2절·#5 A 의견: 같은 주체의 HTTP·MCP 간 같은 ID 혼용은 입력이 같아도 충돌이다."""
    session.act(request("go", {"type": "travel", "locationId": "square"}))
    applied = present(session, "shown", first)
    assert applied["status"] == "accepted"
    version = session.state_version
    crossed = present(session, "shown", second)
    assert crossed["error"]["code"] == "REQUEST_CONFLICT"
    assert session.state_version == version
    # 처음 경로로 다시 보내면 기존 결과가 재생된다.
    assert present(session, "shown", first) == {**applied, "replayed": True}


def test_record_id_across_http_and_mcp_conflicts(session):
    arguments = {
        "sessionId": "s-1",
        "requestId": "note-req",
        "causationEventId": ARRIVAL,
        "record": {
            "kind": "inference",
            "summary": "메모",
            "basisRefs": [{"type": "evidence", "id": "E01"}],
        },
    }
    session.act(request("go", TRAVEL))
    assert session.add_record(copy.deepcopy(arguments))["status"] == "accepted"
    call = {"name": "add_investigation_record", "arguments": copy.deepcopy(arguments)}
    crossed = call_game_tool(session, Principal.investigator(), call)
    assert crossed["outcome"]["value"]["error"]["code"] == "REQUEST_CONFLICT"
    assert [r["id"] for r in session.notebook_records() if r["id"].startswith("note-")] == [
        "note-1"
    ]
    assert session.add_record(copy.deepcopy(arguments))["replayed"] is True


def test_receipt_without_operation_never_replays(case, session):
    """경로가 없는 요청 기록은 출처를 알 수 없으므로 어느 경로로 와도 재생·재실행하지 않는다.

    형식 1은 거부하지만, 요청 경로를 남기기 전의 개발 중 형식 2 저장본에도 경로가 없을 수 있다.
    """
    note = {
        "sessionId": "s-1",
        "requestId": "legacy-note",
        "causationEventId": ARRIVAL,
        "record": {
            "kind": "inference",
            "summary": "메모",
            "basisRefs": [{"type": "evidence", "id": "E01"}],
        },
    }
    session.act(request("go", {"type": "travel", "locationId": "square"}))
    present(session, "legacy", "http")
    session.add_record(copy.deepcopy(note))
    snapshot = session.to_snapshot()
    for receipt in snapshot["state"]["receipts"]["investigator"].values():
        del receipt["operation"]
    restored = GameSession.from_snapshot(case, snapshot)
    version = restored.state_version
    records = restored.notebook_records()

    travel = restored.act(request("go", {"type": "travel", "locationId": "square"}))
    assert travel["error"]["code"] == "REQUEST_CONFLICT"
    for path in ("http", "mcp"):
        assert present(restored, "legacy", path)["error"]["code"] == "REQUEST_CONFLICT"
    assert restored.add_record(copy.deepcopy(note))["error"]["code"] == "REQUEST_CONFLICT"
    call = {"name": "add_investigation_record", "arguments": copy.deepcopy(note)}
    crossed = call_game_tool(restored, Principal.investigator(), call)
    assert crossed["outcome"]["value"]["error"]["code"] == "REQUEST_CONFLICT"
    assert restored.state_version == version
    assert restored.notebook_records() == records


# ---------- 1-5 적용 전 실패 표시 ----------


def test_responder_failure_is_marked_not_sent(session, contract):
    session.act(request("go", {"type": "travel", "locationId": "square"}))
    action = {"type": "question", "npcId": "taeseok", "text": "어제 어디 있었나요?"}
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


def test_fatal_window_lies_inside_clinic_stay(case):
    """E05의 복귀 시각과 체류 확인 구간을 구분하고, 치명상 추정 구간(E12)이 체류 구간 안에 든다."""
    stay = case.evidence["E05"]["eventAt"]
    fatal = case.evidence["E12"]["eventAt"]
    broad = case.evidence["E02"]["eventAt"]
    assert stay == {"kind": "range", "dayOffset": -1, "fromMinute": 1185, "toMinute": 1215}
    assert "18:30" in case.evidence["E05"]["eventTime"]
    assert stay["fromMinute"] <= fatal["fromMinute"] <= fatal["toMinute"] <= stay["toMinute"]
    # 초동 기록(E02)의 넓은 사망 추정은 추가 감식(E12)의 구간을 포함한다.
    assert broad["fromMinute"] <= fatal["fromMinute"] and fatal["toMinute"] <= broad["toMinute"]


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
