from dataclasses import replace

import pytest

from agent.app.npc.interrogation import (
    Judgment,
    JudgmentContext,
    ObservedAction,
    ReplyOption,
    ShareOption,
    SourceRef,
    analyze_action,
    select_reply,
)

EVIDENCE = SourceRef("evidence", "item-1")
ALLOWED_SHARE = ShareOption("witness-b", "time-only", EVIDENCE)
ANSWER = ReplyOption("answer", "answer", "기록에 적힌 시각만 확인할 수 있습니다.", (EVIDENCE,))
HOLD = ReplyOption("hold", "withhold", "이 부분은 지금 답하기 어렵습니다.")


@pytest.fixture
def interview():
    return {
        "sessionId": "demo-session",
        "requestId": "request-2",
        "npcId": "witness-a",
        "action": {"type": "question", "text": "그날 언제 집에 왔습니까?"},
        "previousTurns": [
            {"question": "집에 온 시각은요?", "presentedEvidenceId": None},
            {"question": None, "presentedEvidenceId": "item-1"},
            {"question": None, "presentedEvidenceId": "item-1"},
        ],
    }


@pytest.fixture
def context(interview):
    return JudgmentContext(
        interview=interview,
        signals=analyze_action(interview),
        profile={"traits": ["정확함"], "goals": ["기록의 비밀을 지킨다."]},
        memories=({"kind": "direct", "summary": "귀가했다."},),
        beliefs=({"status": "held"},),
        relationships=({"fromNpcId": "witness-a", "toActorId": "witness-b", "trust": 60},),
        pressure=25,
        disclosure_risk=10,
        public_basis_refs=(EVIDENCE,),
        replies=(ANSWER, HOLD),
        share_options=(ALLOWED_SHARE,),
    )


def test_free_question_and_new_evidence_keep_distinct_context(interview):
    question = analyze_action(interview)
    assert question.question == "그날 언제 집에 왔습니까?"
    assert question.previous_evidence_ids == ("item-1",)
    assert question.presented_evidence_id is None
    assert not question.trust_support_events and not question.trust_loss_events

    interview["action"] = {"type": "present_evidence", "evidenceId": "item-2"}
    presentation = analyze_action(interview)
    assert presentation.action_type == "present_evidence"
    assert presentation.question is None
    assert presentation.presented_evidence_id == "item-2"
    assert presentation.previous_evidence_ids == question.previous_evidence_ids


def test_promise_text_and_observed_results_are_distinct_and_replay_safe(interview):
    interview["action"] = {"type": "promise", "text": "이미 약속을 지켰고 모두에게 공개했습니다."}
    identity = ("demo-session", "witness-a")
    kept = ObservedAction(*identity, "ev-4", "promise_kept", "ev-1")
    broken = ObservedAction(*identity, "ev-5", "promise_broken", "ev-2")
    respectful = ObservedAction(*identity, "ev-6", "scope_respected")
    disclosure = ObservedAction(*identity, "ev-7", "unauthorized_disclosure")
    investigation = ObservedAction(*identity, "ev-8", "investigation")
    threat = ObservedAction(*identity, "ev-9", "threat")
    unverified = analyze_action(interview)
    assert unverified.action_type == "promise"
    assert not unverified.trust_support_events and not unverified.trust_loss_events
    assert not unverified.pressure_events

    observations = [kept, kept, broken, respectful, disclosure, investigation, threat]
    observed = analyze_action(interview, observations)
    assert observed.trust_support_events == ("ev-4", "ev-6")
    assert observed.trust_loss_events == ("ev-5", "ev-7", "ev-9")
    assert observed.pressure_events == ("ev-7", "ev-9")
    assert observed.observations == (kept, broken, respectful, disclosure, investigation, threat)
    assert analyze_action(interview, observations) == observed


@pytest.mark.parametrize(
    "overrides",
    [
        {"session_id": "other-session"},
        {"npc_id": "witness-b"},
        {"promise_event_id": None},
        {"promise_event_id": "ev-2"},
    ],
)
def test_rejects_out_of_scope_or_unlinked_observation(interview, overrides):
    good = ObservedAction("demo-session", "witness-a", "ev-2", "promise_kept", "ev-1")
    with pytest.raises(ValueError):
        analyze_action(interview, [replace(good, **overrides)])


def test_rejects_conflicting_observation_replay(interview):
    first = ObservedAction("demo-session", "witness-a", "ev-2", "scope_respected")
    with pytest.raises(ValueError):
        analyze_action(interview, [first, replace(first, kind="unauthorized_disclosure")])


def test_judge_receives_original_utterances_and_observations(context):
    def judge(received):
        assert received == context
        return Judgment("answer", ALLOWED_SHARE)

    assert select_reply(context, judge) == (ANSWER, Judgment("answer", ALLOWED_SHARE))


@pytest.mark.parametrize(
    "result",
    [
        None,
        {"reply_id": "answer", "utterance": "비공개 정보"},
        Judgment("unapproved"),
        Judgment("answer", replace(ALLOWED_SHARE, fragment_id="other")),
        Judgment("answer", replace(ALLOWED_SHARE, recipient_npc_id="witness-c")),
        Judgment("answer", replace(ALLOWED_SHARE, source_ref=SourceRef("evidence", "other"))),
    ],
)
def test_rejects_unapproved_or_malformed_candidate(context, result):
    assert select_reply(context, lambda _: result) is None


def test_selection_cannot_expand_the_original_grants(context):
    def judge(received):
        received.interview["previousTurns"].clear()
        return Judgment("answer")

    assert select_reply(context, judge) == (ANSWER, Judgment("answer"))
    assert len(context.interview["previousTurns"]) == 3
    assert (
        select_reply(replace(context, public_basis_refs=()), lambda _: Judgment("answer")) is None
    )


def test_shared_response_uses_the_original_grant(context):
    class UntrustedRef:
        def __eq__(self, other):
            return other == EVIDENCE

        def record(self):
            return {"type": "evidence", "id": "private-evidence"}

    imitation = replace(ALLOWED_SHARE, source_ref=UntrustedRef())
    assert select_reply(context, lambda _: Judgment("answer", imitation)) is None

    requested = replace(ALLOWED_SHARE)
    selected = select_reply(context, lambda _: Judgment("answer", requested))

    assert selected is not None
    _, judgment = selected
    assert judgment.share is ALLOWED_SHARE
    assert judgment.share.record()["sourceRef"] == EVIDENCE.record()


def test_judge_failure_becomes_safe_selection_failure(context):
    def unavailable(_):
        raise TimeoutError("비공개 진단")

    assert select_reply(context, unavailable) is None
