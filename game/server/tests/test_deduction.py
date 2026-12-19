"""#15 최종 추리 제출과 증거 판정(TodoList 3-27).

A(김민경)의 `shared/contracts/npc/examples/deduction.json` 네 엔딩·미획득 근거 거절 예시를
실제 세션 판정과 비교하고, 사건 설계(investigation.md)의 근거 조합 규칙을 확인한다.
"""

import copy
import json
import re
from itertools import count
from pathlib import Path

import pytest
from app.game.case_data import DATA_DIR, CaseDataError, parse_case
from app.game.deduction import judge
from app.game.session import GameSession

EXAMPLES = json.loads(
    (
        Path(__file__).resolve().parents[3] / "shared/contracts/npc/examples/deduction.json"
    ).read_text(encoding="utf-8")
)
# 응답기 없이 공식 경로만으로 E01~E07·E09~E12를 모은다(test_investigation과 같은 경로 + E10).
OFFICIAL_ROUTE = [
    ("travel", "office"),
    ("inspect", "scene-report"),
    ("inspect", "pass"),
    ("inspect", "envelope"),
    ("inspect", "tape"),
    ("travel", "archive"),
    ("inspect", "call"),
    ("inspect", "death-inquiry"),
    ("inspect", "old-file"),
    ("inspect", "protection-inquiry"),
    ("inspect", "forensic-reply"),
    ("inspect", "clinic-copy"),
]


def ref(*ids):
    return [{"type": "evidence", "id": item} for item in ids]


def claim(claim_type, value_id, *ids):
    return {"claimType": claim_type, "valueId": value_id, "basisRefs": ref(*ids)}


TRUE_CLAIMS = [
    claim("culprit", "haewon", "E11", "E12", "E05"),
    claim("method", "push-fall", "E11", "E12", "E05"),
    claim("motive", "prevent-disclosure", "E10"),
    claim("victim", "yoonjae", "E06"),
    claim("pastIncident", "jiwoo-survived", "E07", "E09"),
    claim("actualIdentity", "seonwoo", "E09"),
    claim("protectionMotive", "protect-seonwoo", "E01", "E03", "E04"),
]


@pytest.fixture
def session(case):
    return GameSession.new(case, "joint-demo")


@pytest.fixture
def submit(session, contract):
    ids = count(1)

    def run(claims, request_id=None):
        payload = {
            "sessionId": session.session_id,
            "requestId": request_id or f"d-{next(ids)}",
            "action": {"type": "submit_deduction", "claims": claims},
        }
        contract(payload, "ActionRequest")
        result = session.act(payload)
        contract(result, "ActionResult")
        return result

    return run


@pytest.fixture
def investigated(session):
    for index, (action_type, target) in enumerate(OFFICIAL_ROUTE):
        field = "locationId" if action_type == "travel" else "objectId"
        payload = {
            "sessionId": session.session_id,
            "requestId": f"route-{index}",
            "action": {"type": action_type, field: target},
        }
        assert session.act(payload)["status"] == "accepted", target
    return session


def without_id(verdict):
    return {key: value for key, value in verdict.items() if key != "verdictId"}


@pytest.mark.parametrize(
    "example",
    [item for item in EXAMPLES if "verdictId" in item["expected"]],
    ids=lambda item: item["request"]["requestId"],
)
def test_contract_examples_match_server_verdict(investigated, submit, contract, example):
    result = submit(example["request"]["action"]["claims"], example["request"]["requestId"])
    assert result["status"] == "accepted"
    contract(result["verdict"], "Verdict")
    assert without_id(result["verdict"]) == without_id(example["expected"])


def test_unacquired_basis_is_rejected_like_contract_example(session, submit):
    """E09를 얻기 전 제출은 판정하지 않고 거절한다. 세션 상태도 바뀌지 않는다."""
    example = next(item for item in EXAMPLES if item["expected"].get("status") == "rejected")
    before = session.public_state()
    result = submit(example["request"]["action"]["claims"], example["request"]["requestId"])
    assert {key: result[key] for key in ("status", "error")} == example["expected"]
    assert session.verdict is None
    assert session.public_state() == before


def test_true_needs_all_seven_claims_and_alternative_motive_basis(investigated, submit):
    result = submit(TRUE_CLAIMS)
    assert result["verdict"]["ending"] == "true"
    assert result["verdict"]["caseSolved"] is True
    assert result["title"] == "아무도 죽지 않았던 날"


def test_culprit_only_is_incomplete(investigated, submit):
    """범인 이름만 맞히면 실패다."""
    verdict = submit([claim("culprit", "haewon", "E11", "E12", "E05")])["verdict"]
    assert verdict["ending"] == "incomplete"
    assert verdict["caseSolved"] is False
    assert verdict["claims"][0]["status"] == "proven"


def test_irrelevant_owned_evidence_does_not_prove(investigated, submit):
    """보유한 증거라도 주장과 무관하면 근거 부족이다."""
    claims = copy.deepcopy(TRUE_CLAIMS[:4])
    claims[0] = claim("culprit", "haewon", "E01", "E02", "E03")
    verdict = submit(claims)["verdict"]
    assert verdict["ending"] == "incomplete"
    assert verdict["claims"][0]["status"] == "unproven"
    # 동기는 범인 입증에 기대므로 함께 미입증이 된다.
    assert verdict["claims"][2]["status"] == "unproven"


def test_missing_required_evidence_in_combination_is_unproven(investigated, submit):
    """E05가 빠진 기록 조합은 현재 사건을 입증하지 못한다."""
    claims = copy.deepcopy(TRUE_CLAIMS[:4])
    claims[0] = claim("culprit", "haewon", "E11", "E12")
    assert submit(claims)["verdict"]["ending"] == "incomplete"


def test_wrong_value_with_right_basis_is_unproven(investigated, submit):
    claims = copy.deepcopy(TRUE_CLAIMS)
    claims[1] = claim("method", "blunt-blow", "E11", "E12", "E05")
    verdict = submit(claims)["verdict"]
    assert verdict["ending"] == "incomplete"
    assert verdict["claims"][1]["status"] == "unproven"


def test_extra_basis_beyond_combination_is_allowed(investigated, submit):
    claims = copy.deepcopy(TRUE_CLAIMS[:4])
    claims[3] = claim("victim", "yoonjae", "E06", "E04", "E01")
    assert submit(claims)["verdict"]["ending"] == "normal"


def test_taeseok_as_culprit_is_bad_even_with_other_claims_proven(investigated, submit):
    claims = copy.deepcopy(TRUE_CLAIMS)
    claims[0] = claim("culprit", "taeseok", "E01")
    verdict = submit(claims)["verdict"]
    assert verdict["ending"] == "bad"
    assert verdict["caseSolved"] is False


def test_empty_report_is_incomplete(investigated, submit):
    assert submit([])["verdict"]["ending"] == "incomplete"


def test_verdict_is_final_and_replay_returns_same_result(investigated, submit, session):
    first = submit(TRUE_CLAIMS, "final")
    version = session.state_version
    replay = submit(TRUE_CLAIMS, "final")
    assert replay == {**first, "replayed": True}
    again = submit(TRUE_CLAIMS[:4], "another")
    assert again["status"] == "rejected"
    assert again["error"]["code"] == "UNAVAILABLE"
    assert session.verdict["ending"] == "true"
    assert session.state_version == version


def test_verdict_changes_state_version_but_not_time_or_public_events(investigated, submit):
    session = investigated
    before = session.public_state()
    submit(TRUE_CLAIMS)
    after = session.public_state()
    assert after["stateVersion"] == before["stateVersion"] + 1
    assert after["gameMinute"] == before["gameMinute"]
    assert after["events"] == before["events"]


def test_verdict_survives_snapshot(investigated, submit, case):
    submit(TRUE_CLAIMS)
    restored = GameSession.from_snapshot(case, investigated.to_snapshot())
    assert restored.verdict == investigated.verdict


def test_old_snapshot_without_notebook_fields_still_loads(case):
    snapshot = GameSession.new(case, "old").to_snapshot()
    del snapshot["state"]["records"]
    del snapshot["state"]["verdict"]
    restored = GameSession.from_snapshot(case, snapshot)
    assert restored.verdict is None
    assert restored.notebook_records()[0]["id"] == "evidence.E01"


@pytest.mark.parametrize(
    "claims",
    [
        "culprit",
        [claim("culprit", "haewon"), claim("culprit", "taeseok")],
        [{"claimType": "weapon", "valueId": "knife", "basisRefs": []}],
        [{"claimType": "culprit", "valueId": "haewon"}],
        [{"claimType": "culprit", "valueId": "haewon", "basisRefs": ref("E01", "E01")}],
        [
            {
                "claimType": "culprit",
                "valueId": "haewon",
                "basisRefs": [{"type": "rumor", "id": "x"}],
            }
        ],
        [claim("culprit", "haewon")] * 8,
        [{"claimType": ["culprit"], "valueId": "haewon", "basisRefs": ref("E01")}],
        [{"claimType": {"culprit": 1}, "valueId": "haewon", "basisRefs": ref("E01")}],
        [{"claimType": "culprit", "valueId": "haewon", "basisRefs": [{"type": [], "id": "E01"}]}],
    ],
)
def test_malformed_deduction_is_invalid_request(session, claims):
    payload = {
        "sessionId": session.session_id,
        "requestId": "bad-format",
        "action": {"type": "submit_deduction", "claims": claims},
    }
    result = session.act(payload)
    assert result["error"]["code"] == "INVALID_REQUEST"
    assert session.verdict is None


def test_judge_ignores_unknown_statement_refs_for_proof(case):
    """일반 면담 답변(이벤트 ID)은 채점 조합에 들지 않는다. 소유 확인은 세션이 먼저 한다."""
    claims = [
        {
            "claimType": "culprit",
            "valueId": "haewon",
            "basisRefs": [{"type": "statement", "id": "ev-9"}, *ref("E10", "E12", "E05")],
        }
    ]
    assert judge(case.deduction, claims)["claims"][0]["status"] == "unproven"


def statement(statement_id, *ids):
    return [{"type": "statement", "id": statement_id}, *ref(*ids)]


def test_judge_scores_official_statement_combination(case):
    """진술 조합(investigation.md): 해원의 밀침·낙상 진술 + E10 + E12 + E05, 태석·선우 진술 + E01 + E04."""
    statements = {
        "st-haewon-push-and-fall": "haewon-push-and-fall",
        "st-taeseok-protection-motive": "taeseok-protection-motive",
        "st-seonwoo-protection-conversation": "seonwoo-protection-conversation",
    }
    claims = [
        {
            "claimType": "culprit",
            "valueId": "haewon",
            "basisRefs": statement("st-haewon-push-and-fall", "E10", "E12", "E05"),
        },
        {
            "claimType": "protectionMotive",
            "valueId": "protect-seonwoo",
            "basisRefs": [
                *statement("st-taeseok-protection-motive", "E01", "E04"),
                {"type": "statement", "id": "st-seonwoo-protection-conversation"},
            ],
        },
    ]
    decided = judge(case.deduction, claims, statements)
    assert [c["status"] for c in decided["claims"]] == ["proven", "proven"]
    # 승인되지 않았거나 정정돼 채점 목록에 없는 진술은 세지 않는다. 한쪽 진술만 있어도 부족하다.
    assert judge(case.deduction, claims)["claims"][0]["status"] == "unproven"
    partial = {key: value for key, value in statements.items() if "seonwoo" not in key}
    assert judge(case.deduction, claims, partial)["claims"][1]["status"] == "unproven"


def test_meeting_admission_alone_does_not_prove_culprit(case):
    """해원이 만남만 인정하면 진술 조합이 성립하지 않는다."""
    claims = [
        {
            "claimType": "culprit",
            "valueId": "haewon",
            "basisRefs": statement("st-haewon-meeting-admission", "E10", "E12", "E05"),
        }
    ]
    decided = judge(
        case.deduction, claims, {"st-haewon-meeting-admission": "haewon-meeting-admission"}
    )
    assert decided["claims"][0]["status"] == "unproven"


def give_statement(session, npc_id, candidate_id, request_id):
    """NPC가 있는 곳으로 가서 공식 진술 제안을 받아 승인시킨다."""
    place = session.npc_location(npc_id)
    if place != session.location_id:
        travel = {"type": "travel", "locationId": place}
        session.act(
            {"sessionId": session.session_id, "requestId": f"{request_id}-t", "action": travel}
        )
    action = {"type": "persuade", "npcId": npc_id, "text": "사실대로 말씀해 주세요"}

    def responder(context):
        return {
            "sessionId": context["sessionId"],
            "requestId": context["requestId"],
            "npcId": context["npcId"],
            "status": "proposed",
            "basisRefs": [],
            "decision": {"decision": "withhold", "reason": "no_candidate"},
            "statementCandidateId": candidate_id,
        }

    payload = {"sessionId": session.session_id, "requestId": request_id, "action": action}
    result = session.act(payload, responder)
    assert result["displayKind"] == "testimony", result
    return result["statementId"]


def test_statement_route_reaches_true_without_e11_or_e03(investigated, submit):
    """공식 진술로 E11(녹음)·E03(출입증) 없이 현재 책임자·경위와 태석의 자백 이유를 입증한다."""
    haewon = give_statement(investigated, "haewon", "haewon-push-and-fall", "p-1")
    taeseok = give_statement(investigated, "taeseok", "taeseok-protection-motive", "p-2")
    seonwoo = give_statement(investigated, "seonwoo", "seonwoo-protection-conversation", "p-3")
    claims = [
        {
            "claimType": "culprit",
            "valueId": "haewon",
            "basisRefs": statement(haewon, "E10", "E12", "E05"),
        },
        {
            "claimType": "method",
            "valueId": "push-fall",
            "basisRefs": statement(haewon, "E10", "E12", "E05"),
        },
        claim("motive", "prevent-disclosure", "E10"),
        claim("victim", "yoonjae", "E06"),
        claim("pastIncident", "jiwoo-survived", "E07", "E09"),
        claim("actualIdentity", "seonwoo", "E09"),
        {
            "claimType": "protectionMotive",
            "valueId": "protect-seonwoo",
            "basisRefs": [*statement(taeseok, "E01", "E04"), {"type": "statement", "id": seonwoo}],
        },
    ]
    result = submit(claims)
    assert result["verdict"]["ending"] == "true"


def test_corrected_statement_is_not_scored(case):
    """정정 사슬은 마지막 승인 진술만 센다. 세션이 넘기는 채점 목록에서 원 진술이 빠진다."""
    session = GameSession.new(case, "chain")
    travel = {"type": "travel", "locationId": session.npc_location("haewon")}
    session.act({"sessionId": "chain", "requestId": "t", "action": travel})
    denial = give_statement(session, "haewon", "haewon-meeting-denial", "p-1")
    correction = give_statement(session, "haewon", "haewon-meeting-correction", "p-2")
    assert session.latest_statement_candidates() == {correction: "haewon-meeting-correction"}
    assert denial not in session.latest_statement_candidates()


def test_public_options_hide_answers_and_proofs(case):
    text = json.dumps(case.deduction.public_options(), ensure_ascii=False)
    assert "answer" not in text
    assert "proofs" not in text
    assert "E11" not in text
    types = [item["claimType"] for item in case.deduction.public_options()]
    assert types[:4] == ["culprit", "method", "motive", "victim"]


def test_public_options_guide_basis_kinds_without_ids(case):
    """입증 부족 안내(플레이 테스트 피드백)는 필요한 근거의 종류만 적고 증거·진술 ID는 넣지 않는다."""
    options = {item["claimType"]: item for item in case.deduction.public_options()}
    assert all(item["basisHint"] for item in options.values())
    assert not re.search(r"E\d{2}|statement:", json.dumps(options, ensure_ascii=False))
    assert options["motive"]["requiresProven"] == "culprit"
    assert options["culprit"]["requiresProven"] is None


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["deduction"]["claims"].pop(), "모든 주장 종류"),
        (lambda d: d["deduction"]["claims"][0].update(answer="nobody"), "선택지와 정답"),
        (lambda d: d["deduction"]["claims"][0].update(proofs=[["E99"]]), "정의되지 않은 증거"),
        (
            lambda d: d["deduction"]["claims"][0].update(proofs=[["statement:nobody"]]),
            "정의되지 않은 증거·진술 후보",
        ),
        # 발췌가 있는 E09는 발췌 단위로만 근거 조합에 쓴다(#73·#119 합의).
        (
            lambda d: d["deduction"]["claims"][5].update(proofs=[["E09"]]),
            "정의되지 않은 증거",
        ),
        (
            lambda d: d["deduction"]["claims"][5].update(proofs=[["E09#nobody"]]),
            "정의되지 않은 증거",
        ),
        (
            lambda d: d["deduction"]["claims"][5].update(proofs=[["E01#e09-identity"]]),
            "정의되지 않은 증거",
        ),
        (lambda d: d["deduction"]["endings"].pop("bad"), "네 가지 기본 엔딩"),
        (
            lambda d: d["deduction"]["endings"]["bad"].pop("reactionFallback"),
            "bad 엔딩의 제목·설명·기본 마지막 대사",
        ),
        (
            lambda d: d["deduction"]["endings"]["true"].update(reactionFallback=" "),
            "true 엔딩의 제목·설명·기본 마지막 대사",
        ),
        (lambda d: d["deduction"].update(badCulprit="nobody"), "Bad 엔딩"),
    ],
)
def test_invalid_deduction_rules_are_refused(change, message):
    raw = json.loads((DATA_DIR / "case-01.json").read_text(encoding="utf-8"))
    change(raw)
    with pytest.raises(CaseDataError, match=message):
        parse_case(raw)


def test_e09_claims_are_scored_by_fragment(case):
    """#73·#119 합의: 과거 사건은 E07 + `e09-protection`, 실제 신원은 `e09-identity`로 입증한다.

    제출 형식은 증거 단위(E09) 그대로다. E09를 냈어도 그 발췌를 확보하지 않았으면 입증되지 않는다.
    """
    claims = [
        claim("pastIncident", "jiwoo-survived", "E07", "E09"),
        claim("actualIdentity", "seonwoo", "E09"),
    ]

    def statuses(fragments):
        decided = judge(case.deduction, claims, fragments=fragments)
        return [item["status"] for item in decided["claims"]]

    assert statuses({"E09": frozenset({"e09-protection", "e09-identity"})}) == ["proven"] * 2
    assert statuses({"E09": frozenset({"e09-protection"})}) == ["proven", "unproven"]
    assert statuses({"E09": frozenset({"e09-identity"})}) == ["unproven", "proven"]
    # 증거 보유 표시만으로는 발췌 입증을 대신하지 않는다.
    assert statuses({}) == ["unproven", "unproven"]
    # 발췌를 확보했어도 E09를 근거로 내지 않으면 입증되지 않는다.
    without = [claim("actualIdentity", "seonwoo", "E07")]
    decided = judge(case.deduction, without, fragments={"E09": frozenset({"e09-identity"})})
    assert decided["claims"][0]["status"] == "unproven"


def test_official_lookup_records_both_e09_fragments(investigated):
    assert investigated.acquired_fragments() == {
        "E09": frozenset({"e09-protection", "e09-identity"})
    }


def test_snapshot_before_fragment_records_keeps_e09_fragments(investigated, submit, case):
    """발췌별 기록 이전 저장본: E09는 두 발췌를 함께 주는 공식 조회로만 얻었으므로 둘 다 확보한 것으로 본다."""
    snapshot = investigated.to_snapshot()
    del snapshot["state"]["evidenceFragments"]
    restored = GameSession.from_snapshot(case, snapshot)
    assert restored.acquired_fragments() == investigated.acquired_fragments()
    fresh = GameSession.new(case, "fresh").to_snapshot()
    del fresh["state"]["evidenceFragments"]
    assert GameSession.from_snapshot(case, fresh).acquired_fragments() == {}


def test_e09_proofs_match_contract_disclosure_example(case):
    """A의 `e09-disclosure.json` `deductionBasis`(주장별 필요한 증거 + E09 발췌)와 판정 규칙이 같다."""
    example = json.loads(
        (
            Path(__file__).resolve().parents[3]
            / "shared/contracts/npc/examples/e09-disclosure.json"
        ).read_text(encoding="utf-8")
    )
    for basis in example["deductionBasis"]:
        fragment = basis["basis"]
        expected = {
            *basis["requiredEvidenceIds"],
            f"{fragment['id']}#{fragment['fragmentId']}",
        }
        assert case.deduction.claims[basis["claimType"]].proofs == (frozenset(expected),)
