"""CASE 01 interrogation and decision regression against the active NPC data."""

import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from agent.app.npc import contracts as contract_module
from agent.app.npc import state as state_module
from agent.app.npc.interrogation import (
    Judgment,
    ObservedAction,
    ReplyOption,
    ShareOption,
    SourceRef,
)
from agent.app.npc.interrogation_host import SAFE_UTTERANCE, respond_to_interview

SESSION_ID = "joint-demo"
CASE_VERSION = "case-01-draft-2"
E04 = SourceRef("evidence", "E04")
PUBLIC_REPLY = ReplyOption(
    "time", "answer", "통화 기록의 시각과 자백서의 시각을 대조해 보겠습니다.", (E04,)
)
HOLD = ReplyOption("hold", "withhold", "그 부분은 더 확인하고 답하겠습니다.")
PRIVATE_MARKER = "비공개-원문"


@pytest.fixture(scope="module")
def contracts():
    return contract_module.Contracts()


@pytest.fixture
def session(contracts):
    return state_module.NpcSession(SESSION_ID, CASE_VERSION, contracts=contracts)


@pytest.fixture
def example():
    return json.loads(
        (contract_module.CONTRACTS / "examples/case-01-npc.json").read_text(encoding="utf-8")
    )


def answer(session, contracts, interview, judge, **kwargs):
    return respond_to_interview(
        session,
        contract_module.NpcPrincipal(SESSION_ID, interview["npcId"]),
        interview,
        judge=judge,
        contracts=contracts,
        **({"replies": [PUBLIC_REPLY, HOLD], "public_basis_refs": [E04]} | kwargs),
    )


def test_existing_modules_and_schemas_load_from_this_worktree(pytestconfig):
    root = pytestconfig.rootpath
    if root.name == "agent":
        root = root.parent
    for module in (contract_module, state_module):
        assert Path(module.__file__).resolve().parent == (root / "agent/app/npc").resolve()
    assert contract_module.CONTRACTS == root / "shared/contracts/npc"


def test_b_v1_evidence_input_projects_actual_state_and_assembles_response(session, contracts):
    # PR #36 / shared/contracts/interview-context.json at a23b874, before the ID transition.
    interview = {
        "caseId": "case-01",
        "sessionId": SESSION_ID,
        "requestId": "r-5",
        "locationId": "square",
        "gameMinute": 853,
        "npcId": "taeseok",
        "action": {"type": "present_evidence", "npcId": "taeseok", "evidenceId": "E04"},
        "previousTurns": [],
        "presentedEvidence": {
            "id": "E04",
            "title": "19시 통화 기록",
            "source": "공개 수사 자료 · 통화 내역과 상대 진술",
            "eventTime": "전날 19:00",
            "detail": "통화 내역의 19시 발신과 상대의 확인 진술이 일치한다. 피해자가 태석이 자백한 시각 뒤에도 살아 있었다는 근거다.",
        },
    }
    memory = "initial-taeseok-argument-account"

    def judge(view):
        seen.append(view)
        return Judgment("time")

    seen = []
    result = answer(
        session,
        contracts,
        interview,
        judge,
        allowed_memory_ids=frozenset({memory, "initial-haewon-last-encounter"}),
        allowed_belief_ids=frozenset({"argument-caused-death"}),
    )
    (view,) = seen
    owner = session.decision_state(
        contract_module.NpcPrincipal(SESSION_ID, "taeseok"), session_id=SESSION_ID, npc_id="taeseok"
    )
    assert view.interview == interview
    assert view.signals.presented_evidence_id == "E04"
    assert view.profile["traits"] == owner["profile"]["traits"]
    assert view.profile["goals"] == owner["profile"]["goals"]
    assert "secrets" not in view.profile
    assert [row["memoryId"] for row in view.memories] == [memory]
    assert view.memories[0]["kind"] == "transmitted"
    assert len(view.beliefs) == 1 and view.beliefs[0]["status"] == "held"
    assert view.public_basis_refs == (E04,)
    assert result == {
        "sessionId": SESSION_ID,
        "requestId": "r-5",
        "npcId": "taeseok",
        "status": "proposed",
        "utterance": PUBLIC_REPLY.utterance,
        "basisRefs": [E04.record()],
        "decision": {"decision": "withhold", "reason": "no_candidate"},
    }
    contracts.validate("agent", "InterviewResponse", result)
    assert session.snapshot()["entries"] == []


def _repeat_turn(npc_id):
    return {
        "eventId": "prior-question",
        "sourceId": npc_id,
        "gameMinute": 845,
        "kind": "testimony",
        "intent": "question",
        "question": "그 시간에 어디 있었습니까?",
        "presentedEvidenceId": None,
        "text": "확인한 사실부터 말씀드리죠.",
    }


@pytest.mark.parametrize(
    ("npc_id", "location", "expected_mode"),
    [
        ("taeseok", "square", "withhold"),
        ("yeojin", "archive", "answer"),
        ("haewon", "cafe", "withhold"),
        ("seonwoo", "clinic", "clarify"),
    ],
)
def test_same_question_uses_actual_goals_and_separately_authorized_replies(
    session, contracts, example, npc_id, location, expected_mode
):
    interview = deepcopy(example["interview"])
    interview.update(
        npcId=npc_id,
        locationId=location,
        action={"type": "question", "npcId": npc_id, "text": "기록으로 무엇을 확인할 수 있나요?"},
        presentedEvidence=None,
    )
    clarify = ReplyOption("clarify", "clarify", "어떤 기록을 뜻하는지 알려 주시겠어요?")
    options = [HOLD, clarify, PUBLIC_REPLY]
    refs = [E04] if npc_id == "yeojin" else []
    seen = []

    def judge(view):
        seen.append(view)
        goals = " ".join(view.profile["goals"])
        if "선우를 지키고" in goals or "현재 책임" in goals:
            return Judgment("hold")
        if view.public_basis_refs:
            return Judgment("time")
        return Judgment("clarify")

    response = answer(session, contracts, interview, judge, replies=options, public_basis_refs=refs)
    (view,) = seen
    assert view.profile["npcId"] == npc_id
    assert (PUBLIC_REPLY in view.replies) == bool(refs)
    expected = next(row for row in options if row.mode == expected_mode)
    assert response["status"] == "proposed"
    assert response["utterance"] == expected.utterance
    assert response["basisRefs"] == [ref.record() for ref in expected.basis_refs]


def test_personal_and_world_question_can_use_public_profile_goal(session, contracts, example):
    npc_id = "yeojin"
    interview = example["interview"] | {
        "npcId": npc_id,
        "locationId": "archive",
        "action": {
            "type": "question",
            "npcId": npc_id,
            "text": "마을 기록을 정리하는 이유가 무엇인가요?",
        },
        "presentedEvidence": None,
    }
    reply = ReplyOption("goal", "answer", "마을 기록을 정리해 책으로 내고 싶어요.")
    seen = []

    def judge(view):
        seen.append(view)
        return Judgment("goal" if "출판" in " ".join(view.profile["goals"]) else "hold")

    result = answer(
        session, contracts, interview, judge, replies=[reply, HOLD], public_basis_refs=[]
    )
    (view,) = seen
    assert view.signals.question == interview["action"]["text"]
    assert view.memories == view.beliefs == ()
    assert result["status"] == "proposed" and result["utterance"] == reply.utterance
    assert result["basisRefs"] == []


def test_trust_pressure_and_npc_scope_reach_judge_and_share_needs_approval(
    session, contracts, example
):
    interview = example["interview"]
    haewon = interview["npcId"]
    seed = example["seed"]["npcs"][haewon]
    grant = seed["shareCandidates"][0]
    principal = contract_module.NpcPrincipal(SESSION_ID, haewon)
    expected_relationships = session.context(principal, interview)["relationships"]
    kept = ObservedAction(SESSION_ID, haewon, "kept", "promise_kept", "prior-promise")
    same_question = _repeat_turn(haewon)
    seen = []

    def judge(view):
        seen.append(view)
        if view.signals.trust_support_events and view.share_options:
            return Judgment("time", view.share_options[0])
        return Judgment("hold", withhold_reason="pressure")

    calm = answer(
        session,
        contracts,
        interview,
        judge,
        observations=[kept, kept],
        relationships=seed["relationships"],
        share_candidates=[grant],
    )
    recipient = grant["recipientNpcId"]
    read_received = {
        "principal": contract_module.NpcPrincipal(SESSION_ID, recipient),
        "session_id": SESSION_ID,
        "npc_id": recipient,
        "kind": "transmitted",
        "source_ref": E04.record(),
    }
    assert calm["decision"]["candidate"] == grant
    assert session.snapshot()["entries"] == []
    assert session.query_memories(**read_received) == []

    pressured = deepcopy(interview)
    pressured.update(
        requestId="new-question",
        action={"type": "question", "npcId": haewon, "text": "그 시간에 정확히 어디 있었습니까?"},
        previousTurns=[same_question],
        presentedEvidence=None,
    )
    disclosure = ObservedAction(SESSION_ID, haewon, "breach", "unauthorized_disclosure")
    hold = answer(
        session,
        contracts,
        pressured,
        judge,
        replies=[HOLD],
        observations=[disclosure],
        pressure=70,
        disclosure_risk=60,
    )
    assert hold["utterance"] == HOLD.utterance
    assert hold["decision"] == {"decision": "withhold", "reason": "pressure"}
    assert hold["basisRefs"] == []
    calm_view, pressured_view = seen
    assert calm_view.signals.trust_support_events == ("kept",)
    assert calm_view.relationships == tuple(expected_relationships)
    assert {row["toActorId"] for row in calm_view.relationships} == {
        "taeseok",
        "seonwoo",
        "yeojin",
        "investigator",
    }
    assert calm_view.relationship_to(recipient) == seed["relationships"][0]
    assert pressured_view.interview["previousTurns"] == [same_question]
    assert pressured_view.signals.question == "그 시간에 정확히 어디 있었습니까?"
    assert pressured_view.signals.pressure_events == ("breach",)
    assert pressured_view.pressure == 70 and pressured_view.disclosure_risk == 60
    assert pressured_view.share_options == ()
    assert session.apply_game_event(example["approvedEvent"])
    assert not session.apply_game_event(example["approvedEvent"])
    (received,) = session.query_memories(**read_received)
    assert received["direct"] is False and received["sourceActorId"] == haewon
    assert received["originSourceRef"] == E04.record()

    followup = deepcopy(pressured)
    followup.update(
        requestId="follow-up",
        npcId=recipient,
        action={
            "type": "question",
            "npcId": recipient,
            "text": "어떤 직접 경험을 확인할 수 있나요?",
        },
        previousTurns=[_repeat_turn(recipient)],
    )
    follow_up = ReplyOption("follow-up", "clarify", "우선 전달받은 말의 출처를 확인하고 싶습니다.")
    follow_seen = []

    def follow_judge(view):
        follow_seen.append(view)
        return Judgment("follow-up" if view.memories else "hold")

    follow = answer(
        session,
        contracts,
        followup,
        follow_judge,
        replies=[follow_up, HOLD],
        allowed_memory_ids=frozenset({received["memoryId"]}),
    )
    assert follow["utterance"] == follow_up.utterance and follow["basisRefs"] == []
    (follow_view,) = follow_seen
    assert follow_view.memories == (received,)
    assert follow_view.profile != calm_view.profile
    assert follow_view.interview["previousTurns"] == [_repeat_turn(recipient)]


def test_trust_and_pressure_independently_reach_judge_and_assemble_contract(
    session, contracts, example, monkeypatch
):
    npc_id = example["interview"]["npcId"]
    seed = example["seed"]["npcs"][npc_id]
    (grant,) = seed["shareCandidates"]
    target_id = grant["recipientNpcId"]
    principal = contract_module.NpcPrincipal(SESSION_ID, npc_id)
    relationship = session.get_relationship(
        principal, session_id=SESSION_ID, npc_id=npc_id, target_actor_id=target_id
    )
    seed_id = 2
    low_trust_seed = dict(state_module.CASE_01_RELATIONSHIPS_V1)
    direction = (npc_id, target_id)
    low_trust_seed[direction] = replace(low_trust_seed[direction], trust=35)
    monkeypatch.setitem(state_module._RELATIONSHIP_SEEDS, seed_id, low_trust_seed)
    low_trust_session = state_module.NpcSession(
        SESSION_ID, CASE_VERSION, contracts=contracts, relationship_seed_version=seed_id
    )
    prior_evidence = _repeat_turn(npc_id) | {
        "intent": "present_evidence",
        "question": None,
        "presentedEvidenceId": E04.id,
    }
    interview = example["interview"] | {
        "action": {
            "type": "question",
            "npcId": npc_id,
            "text": "앞서 보여 드린 통화 기록에서 어떤 점이 중요합니까?",
        },
        "previousTurns": [prior_evidence],
        "presentedEvidence": None,
    }
    state = session.decision_state(principal, session_id=SESSION_ID, npc_id=npc_id)
    belief = next(row for row in state["beliefs"] if row["beliefId"] == "confession-time-doubt")
    memory_ids = frozenset(ref["id"] for ref in belief["basisRefs"] if ref["type"] == "memory")
    seen = []

    def scripted_judge(view):
        seen.append(view)
        if view.pressure >= 50:
            return Judgment(HOLD.id, withhold_reason="pressure")
        candidate = view.share_options[0]
        directed = view.relationship_to(candidate.recipient_npc_id)
        if directed is None or directed["trust"] < 60:
            return Judgment(HOLD.id, withhold_reason="low_trust")
        return Judgment(PUBLIC_REPLY.id, candidate)

    high_pressure = 80
    cases = [
        (
            session,
            seed["pressure"],
            PUBLIC_REPLY,
            {"decision": "share", "reason": "sufficient_trust", "candidate": grant},
        ),
        (
            low_trust_session,
            seed["pressure"],
            HOLD,
            {"decision": "withhold", "reason": "low_trust"},
        ),
        (session, high_pressure, HOLD, {"decision": "withhold", "reason": "pressure"}),
    ]
    for case_session, pressure, expected_reply, expected_decision in cases:
        before = case_session.snapshot()
        response = answer(
            case_session,
            contracts,
            interview,
            scripted_judge,
            pressure=pressure,
            disclosure_risk=seed["disclosureRisk"],
            share_candidates=[grant],
            allowed_belief_ids=frozenset({belief["beliefId"]}),
            allowed_memory_ids=memory_ids,
        )
        contracts.validate("agent", "InterviewResponse", response)
        assert response == {
            "sessionId": SESSION_ID,
            "requestId": interview["requestId"],
            "npcId": npc_id,
            "status": "proposed",
            "utterance": expected_reply.utterance,
            "basisRefs": [ref.record() for ref in expected_reply.basis_refs],
            "decision": expected_decision,
        }
        assert case_session.snapshot() == before

    baseline, lower_trust, higher_pressure = seen
    assert baseline.interview == interview
    assert baseline.signals.question == interview["action"]["text"]
    assert baseline.signals.previous_evidence_ids == (E04.id,)
    assert baseline.beliefs == (belief,)
    assert baseline.memories and {row["memoryId"] for row in baseline.memories} == memory_ids
    assert baseline.public_basis_refs == (E04,)
    assert baseline.replies == (PUBLIC_REPLY, HOLD)
    assert [option.record() for option in baseline.share_options] == [grant]
    assert baseline.relationships == tuple(session.context(principal, interview)["relationships"])
    assert baseline.relationship_to(target_id) == relationship
    reverse = session.get_relationship(
        contract_module.NpcPrincipal(SESSION_ID, target_id),
        session_id=SESSION_ID,
        npc_id=target_id,
        target_actor_id=npc_id,
    )
    reordered = replace(baseline, relationships=(reverse, *reversed(baseline.relationships)))
    assert reordered.relationship_to(target_id) == relationship
    assert reordered.relationship_to(npc_id) is None
    assert baseline.relationship_to("investigator")["trust"] == 50
    assert baseline.relationship_to("missing-npc") is None
    assert baseline.pressure == seed["pressure"]
    assert baseline.disclosure_risk == seed["disclosureRisk"]
    assert lower_trust == replace(
        baseline,
        relationships=tuple(
            row | {"trust": 35} if row["toActorId"] == target_id else row
            for row in baseline.relationships
        ),
    )
    assert higher_pressure == replace(baseline, pressure=high_pressure)


@pytest.mark.parametrize("wrong_scope", ["forged_score", "reverse_direction", "other_session"])
def test_untrusted_relationship_context_never_reaches_judge(
    session, contracts, example, wrong_scope
):
    interview = example["interview"]
    npc_id = interview["npcId"]
    (relationship,) = example["seed"]["npcs"][npc_id]["relationships"]
    principal = contract_module.NpcPrincipal(SESSION_ID, npc_id)
    if wrong_scope == "forged_score":
        relationship = relationship | {"trust": 35}
    elif wrong_scope == "reverse_direction":
        recipient = relationship["toActorId"]
        relationship = session.get_relationship(
            contract_module.NpcPrincipal(SESSION_ID, recipient),
            session_id=SESSION_ID,
            npc_id=recipient,
            target_actor_id=npc_id,
        )
    else:
        principal = contract_module.NpcPrincipal("other-session", npc_id)

    decisions = []
    before = session.snapshot()
    with pytest.raises(contract_module.ContractError) as exc:
        respond_to_interview(
            session,
            principal,
            interview,
            judge=decisions.append,
            replies=[HOLD],
            contracts=contracts,
            relationships=[relationship],
        )
    assert exc.value.code == ("SESSION_MISMATCH" if wrong_scope == "other_session" else "FORBIDDEN")
    assert decisions == []
    assert session.snapshot() == before


def present(session, interview, sequence, evidence_id, finding=None):
    event = {
        "type": "player_action_applied",
        "sessionId": SESSION_ID,
        "eventId": f"evidence-event-{sequence}",
        "requestId": f"evidence-request-{sequence}",
        "causationEventId": None,
        "sequence": sequence,
        "gameMinute": 860 + sequence,
        "recordedAt": "2026-12-01T00:00:00Z",
        "payload": {
            "action": {
                "type": "present_evidence",
                "npcId": interview["npcId"],
                "evidenceId": evidence_id,
            }
        },
    }
    observation = {
        "ownerNpcId": interview["npcId"],
        "fragmentId": "authorized-extract",
        "sourceActorId": "investigator",
        "originSourceRef": {"type": "evidence", "id": evidence_id},
        "kind": "official_record",
        "visibility": {"kind": "npc", "npcIds": [interview["npcId"]]},
        "summary": "허용된 공식 발췌를 확인했다.",
    }
    if finding:
        observation["finding"] = finding
    assert session.apply_game_event(event, [observation])
    assert not session.apply_game_event(event, [observation])


@pytest.mark.parametrize("order", [("E05", "E12"), ("E12", "E05")])
def test_only_approved_counterevidence_changes_judgment_context(session, contracts, example, order):
    interview = deepcopy(example["interview"])
    interview.update(npcId="taeseok", locationId="square")
    interview["action"]["npcId"] = "taeseok"
    seen = []
    revised = ReplyOption("revised", "answer", "감식과 행적을 다시 대조하겠습니다.")
    findings = {"E05": "clinic-alibi-confirmed", "E12": "earlier-injury-ruled-out"}

    def judge(view):
        seen.append(view)
        return Judgment("revised" if view.beliefs[0]["status"] == "revised" else "time")

    kwargs = {
        "replies": [PUBLIC_REPLY, revised],
        "allowed_belief_ids": frozenset({"argument-caused-death"}),
    }
    approval_before = session.snapshot()
    assert (
        answer(session, contracts, interview, judge, **kwargs)["utterance"]
        == PUBLIC_REPLY.utterance
    )
    assert session.snapshot() == approval_before
    present(session, interview, 1, "E04")
    assert (
        answer(session, contracts, interview, judge, **kwargs)["utterance"]
        == PUBLIC_REPLY.utterance
    )
    present(session, interview, 2, order[0], findings[order[0]])
    assert (
        answer(session, contracts, interview, judge, **kwargs)["utterance"]
        == PUBLIC_REPLY.utterance
    )
    present(session, interview, 3, order[1], findings[order[1]])
    after = session.snapshot()
    restored = state_module.NpcSession.restore(
        after, session_id=SESSION_ID, case_version=CASE_VERSION, contracts=contracts
    )
    assert answer(restored, contracts, interview, judge, **kwargs)["utterance"] == revised.utterance
    assert [view.beliefs[0]["status"] for view in seen] == ["held", "held", "held", "revised"]
    assert restored.snapshot() == after


@pytest.mark.parametrize(
    "judge",
    [
        lambda _: {"reply_id": "hold", "utterance": PRIVATE_MARKER},
        lambda _: Judgment("private"),
        lambda _: Judgment("time", ShareOption("seonwoo", "wrong-fragment", E04)),
        lambda _: Judgment("hold", withhold_reason=PRIVATE_MARKER),
    ],
)
def test_invalid_judgment_cannot_bypass_contract_or_disclosure(session, contracts, example, judge):
    private = ReplyOption("private", "answer", PRIVATE_MARKER, (SourceRef("evidence", "E09"),))
    before = session.snapshot()
    seen = []

    def record(view):
        seen.append(view)
        return judge(view)

    result = answer(
        session, contracts, example["interview"], record, replies=[HOLD, PUBLIC_REPLY, private]
    )
    assert seen[0].replies == (HOLD, PUBLIC_REPLY)
    assert PRIVATE_MARKER not in repr(seen[0])
    assert result["status"] == "fallback"
    assert result["utterance"] == SAFE_UTTERANCE
    assert result["basisRefs"] == []
    assert result["decision"] == {"decision": "withhold", "reason": "unavailable"}
    assert PRIVATE_MARKER not in repr(result)
    assert session.snapshot() == before


@pytest.mark.parametrize("fails", [True, False])
def test_judge_timeout_and_empty_utterance_fall_back(session, contracts, example, fails):
    def judge(_):
        if fails:
            raise TimeoutError(PRIVATE_MARKER)
        return Judgment("hold")

    result = answer(
        session, contracts, example["interview"], judge, replies=[replace(HOLD, utterance=" ")]
    )
    assert result["status"] == "fallback" and result["utterance"] == SAFE_UTTERANCE
    assert session.snapshot()["entries"] == []


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("sessionId", "other", "SESSION_MISMATCH"),
        ("previousTurns", [_repeat_turn("taeseok")], "FORBIDDEN"),
        (
            "action",
            {"type": "present_evidence", "npcId": "haewon", "evidenceId": "E09"},
            "FORBIDDEN",
        ),
    ],
)
def test_invalid_interview_does_not_reach_judge(session, contracts, example, field, value, code):
    interview = example["interview"] | {field: value}
    invoked = []
    with pytest.raises(contract_module.ContractError) as error:
        answer(session, contracts, interview, invoked.append)
    assert error.value.code == code
    assert not invoked
    assert session.snapshot()["entries"] == []


def test_statement_with_private_basis_does_not_reach_injected_judge(session, contracts, example):
    interview = deepcopy(example["interview"])
    interview["statementCandidates"] = [
        {
            "candidateId": "private-fixture",
            "speakerNpcId": interview["npcId"],
            "canonicalText": PRIVATE_MARKER,
            "basisRefs": [{"type": "evidence", "id": "private-evidence"}],
            "requires": {},
            "corrects": None,
        }
    ]

    contexts = []

    def judge(context):
        contexts.append(context)
        return Judgment(PUBLIC_REPLY.id, statement_candidate_id="private-fixture")

    result = answer(session, contracts, interview, judge)
    [context] = contexts
    assert not context.statement_candidates
    assert PRIVATE_MARKER not in str(context)
    assert result["status"] == "fallback"
    assert "statementCandidateId" not in result
    assert PRIVATE_MARKER not in str(result)


def test_statement_selection_is_independent_of_host_reply_mode(session, contracts, example):
    interview = deepcopy(example["interview"])
    candidate_id = "fixture-observation"
    interview["statementCandidates"] = [
        {
            "candidateId": candidate_id,
            "speakerNpcId": interview["npcId"],
            "canonicalText": "접수실에서 따로 확인한 기록이 있습니다.",
            "basisRefs": [],
            "requires": {},
            "corrects": None,
        }
    ]
    regular = answer(session, contracts, interview, lambda _: Judgment(HOLD.id))
    assert regular["utterance"] == HOLD.utterance
    assert "statementCandidateId" not in regular

    proposal = answer(
        session,
        contracts,
        interview,
        lambda _: Judgment(HOLD.id, statement_candidate_id=candidate_id),
    )
    assert proposal["status"] == "proposed"
    assert proposal["statementCandidateId"] == candidate_id
    assert "utterance" not in proposal
    assert session.snapshot()["entries"] == []
