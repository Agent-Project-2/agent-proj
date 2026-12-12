"""#6 TodoList 2-1·서버·계약 차이 2-5: NPC의 자발적 자료 제공(`offer_evidence`, #16 합의).

서버는 사실 조건(제공 가능 주민·미확보·같은 장소·판정 전)만 본다. 줄지 말지는 A의 NPC 판단이다.
"""

import copy
import json

import pytest
from app.game.case_data import DATA_DIR, CaseDataError, parse_case
from app.game.session import GameSession
from app.mcp.game_tools import Principal, call_game_tool

SID = "s-offer"
TO_SQUARE = {"type": "travel", "locationId": "square"}
TO_CAFE = {"type": "travel", "locationId": "cafe"}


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
    [
        ("taeseok", "E08"),
        ("haewon", "E04"),
        ("haewon", "E99"),
        ("seonwoo", "E09"),
        # 개인 자료(E13·E14·E16)는 보유 주민만 건넨다.
        ("haewon", "E13"),
        ("haewon", "E14"),
        ("haewon", "E16"),
    ],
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


# 사건 설계(investigation.md E13~E16)의 개인 자료와 보유 주민. 현장·기록관 조사로는 얻을 수 없다.
PERSONAL_ITEMS = [("yeojin", "E13"), ("taeseok", "E14"), ("seonwoo", "E16")]


@pytest.mark.parametrize(("npc_id", "evidence_id"), PERSONAL_ITEMS)
def test_personal_item_is_offered_only_by_its_holder(session, contract, npc_id, evidence_id):
    travel = {"type": "travel", "locationId": session.npc_location(npc_id)}
    session.act({"sessionId": SID, "requestId": "t-2", "action": travel})
    assert offer(session, npc_id, "o-1", evidence_id)["status"] == "accepted"
    public = session.public_state()
    contract(public, "PublicSession")
    [item] = [e for e in public["evidence"] if e["id"] == evidence_id]
    assert item["acquired"] == {
        **item["acquired"],
        "method": "voluntary_disclosure",
        "sourceId": npc_id,
    }
    assert any(r["id"] == f"evidence.{evidence_id}" for r in session.notebook_records())
    for record in session.evidence_records():
        contract(record, "EvidenceRecord")


def test_personal_items_are_not_found_by_investigation(case):
    """조사 대상의 결과로 나오지 않는다. 보유 주민의 자발적 제공이 유일한 경로다."""
    found = repr(case.places)
    assert all(f"'{evidence_id}'" not in found for _, evidence_id in PERSONAL_ITEMS)
    assert "'E15'" in found  # 조사 결과의 증거 ID가 이 표현으로 들어 있음을 함께 확인한다


def test_personal_items_are_not_deduction_basis(case):
    """E14는 수첩 제한 기록에만 쓰고 공식 판정 근거에서 뺀다(#16 A 답변). E13·E16도 보조 단서다."""
    basis = {
        item.split("#")[0]
        for rule in case.deduction.claims.values()
        for proof in rule.proofs
        for item in proof
    }
    assert basis.isdisjoint(evidence_id for _, evidence_id in PERSONAL_ITEMS)


def present(session, npc_id, request_id, evidence_id, responder=None):
    action = {"type": "present_evidence", "npcId": npc_id, "evidenceId": evidence_id}
    request = {"sessionId": SID, "requestId": request_id, "action": action}
    return session.act(request, responder)


def test_restricted_item_is_presented_only_within_its_sharing_scope(session, contract):
    """E14는 태석이 사적으로 보여 준 제한 기록이다(#16 A 답변). 다른 주민에게 제시해 본문을 넘기지 않는다."""
    session.act({"sessionId": SID, "requestId": "t-2", "action": TO_SQUARE})
    assert offer(session, "taeseok", "o-1", "E14")["status"] == "accepted"
    contexts = []

    def responder(context):
        contexts.append(context)
        return "편지 이야기는 여기까지만 하죠."

    # 공유한 태석 본인에게는 제시할 수 있다.
    shown = present(session, "taeseok", "p-1", "E14", responder)
    assert shown["status"] == "accepted"
    assert contexts[-1]["presentedEvidence"]["id"] == "E14"

    # 다른 주민에게는 위치와 무관하게 응답기를 부르기 전에 거절한다(같은 장소·다른 장소 모두).
    for npc_id in ("haewon", "yeojin", "seonwoo"):
        version, calls = session.state_version, len(contexts)
        rejected = present(session, npc_id, f"p-{npc_id}", "E14", responder)
        assert rejected["status"] == "rejected"
        assert rejected["error"]["code"] == "UNAVAILABLE"
        assert "E14" not in rejected["error"]["message"]
        assert session.state_version == version and len(contexts) == calls
        assert not any(
            e["payload"].get("action", {}).get("evidenceId") == "E14"
            for e in session.event_page(npc_id, 0, 200)["events"]
        )
        # 재전송도 같은 거절을 재생한다.
        assert present(session, npc_id, f"p-{npc_id}", "E14", responder)["replayed"] is True

    # MCP 도구 경로도 같은 규칙을 거친다.
    session.act({"sessionId": SID, "requestId": "t-3", "action": TO_CAFE})
    call = {
        "name": "present_evidence",
        "arguments": {"sessionId": SID, "requestId": "m-1", "npcId": "haewon", "evidenceId": "E14"},
    }
    contract(call, "Call", schema="mcp")
    value = call_game_tool(session, Principal.investigator(), call, responder)["outcome"]["value"]
    assert value["error"]["code"] == "UNAVAILABLE"

    # 수첩 기록은 남는다(제한 기록).
    assert any(r["id"] == "evidence.E14" for r in session.notebook_records())


def test_unrestricted_personal_item_can_still_be_presented(session):
    """제한 공유는 E14에만 둔다. 다른 개인 자료의 제시 규칙은 바뀌지 않는다."""
    session.act(
        {"sessionId": SID, "requestId": "t-2", "action": {"type": "travel", "locationId": "clinic"}}
    )
    assert offer(session, "seonwoo", "o-1", "E16")["status"] == "accepted"
    session.act({"sessionId": SID, "requestId": "t-3", "action": TO_CAFE})
    result = present(session, "haewon", "p-1", "E16", lambda context: "처음 보는 물건이네요.")
    assert result["status"] == "accepted"


def test_restricted_scope_must_name_residents():
    raw = json.loads((DATA_DIR / "case-01.json").read_text(encoding="utf-8"))
    parse_case(copy.deepcopy(raw))
    broken = copy.deepcopy(raw)
    broken["evidence"]["E14"]["restrictedTo"] = ["nobody"]
    with pytest.raises(CaseDataError):
        parse_case(broken)
