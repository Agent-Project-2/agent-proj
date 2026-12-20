import asyncio
import json
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import httpx2
import pytest
from pydantic_ai.exceptions import ModelHTTPError, UsageLimitExceeded
from pydantic_ai.messages import ModelResponse, ToolCallPart, UserPromptPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.workspaces import LocalWorkspaceBackend

from agent.app.npc import state as state_module
from agent.app.npc.contracts import CONTRACTS, ContractError, Contracts, NpcPrincipal
from agent.app.npc.relationships import RelationshipSignalKind, VerifiedRelationshipSignal
from agent.app.npc.state import NpcSession
from agent.app.skills import runtime
from agent.app.skills.ending import ending_reaction
from agent.app.skills.judgment import DecisionContext, FreeQuestionChoice, expression_materials
from agent.app.skills.runtime import ENDING_FALLBACK, INTERVIEW_SKILL, SOCIAL_SKILL, GameSkills
from agent.app.skills.validation import cases
from agent.runtime_validation.integration_transport import (
    MODELS,
    HttpMeter,
    TrialBudget,
)


@pytest.fixture(scope="module")
def contracts():
    return Contracts()


@pytest.fixture
def fixtures(contracts):
    return {case.name: case for case in cases(contracts)}


@pytest.fixture
def low_trust_case(fixtures, contracts, monkeypatch):
    baseline = fixtures["share-trust"]
    context = baseline.context
    [candidate] = context["shareCandidates"]
    direction = (baseline.principal.npc_id, candidate["recipientNpcId"])
    seed_version = 2
    seed = dict(state_module.CASE_01_RELATIONSHIPS_V1)
    seed[direction] = replace(seed[direction], trust=35)
    monkeypatch.setitem(state_module._RELATIONSHIP_SEEDS, seed_version, seed)
    session = NpcSession(
        baseline.principal.session_id,
        context["interview"]["caseVersion"],
        contracts=contracts,
        relationship_seed_version=seed_version,
    )
    return replace(
        baseline,
        name="share-low-trust-only",
        context=session.context(
            baseline.principal,
            context["interview"],
            share_candidates=context["shareCandidates"],
            pressure=context["pressure"],
            disclosure_risk=context["disclosureRisk"],
        ),
    )


def response(name, args):
    return ModelResponse(parts=[ToolCallPart(name, args, f"call-{name}")])


def conversation(basis=None, *, purpose="cross_check", **fields):
    return {
        "purpose": purpose,
        "certainty": "tentative" if basis is not None else "unknown",
        "grounds": [{"source": basis, "relation": "context"}] if basis is not None else [],
        **fields,
    }


def scripted(model_output, *, first=None, name="submit_judgment"):
    observed = []

    async def reply(messages, info):
        user_parts = [
            part.content
            for message in messages
            for part in message.parts
            if isinstance(part, UserPromptPart)
        ]
        prompt = json.loads(user_parts[0])
        entries = info.model_request_parameters.deferred_capabilities
        observed.append(
            {
                "catalog": {entry.id: (entry.description, entry.active) for entry in entries},
                "prompt": prompt,
                "instructions": info.instructions or "",
                "loaded_body": "".join(part for part in user_parts[1:] if isinstance(part, str)),
                "tools": {tool.name for tool in info.function_tools},
            }
        )
        if len(observed) == 1:
            if first:
                return first
            task = prompt["task"]
            skill = SOCIAL_SKILL if task == "npc_event_action" else INTERVIEW_SKILL
            return response("load_capability", {"id": skill})
        if isinstance(model_output, Exception):
            raise model_output
        if callable(model_output):
            return response(name, model_output(prompt))
        return response(name, model_output)

    return GameSkills(FunctionModel(reply)), observed


def run(case, model_output, **options):
    skills, observed = scripted(model_output, **options)
    return asyncio.run(case.run(skills)), observed


def test_comparison_batches_match_all_twelve_historical_inputs():
    # Recompute historical inputs on 32a54cb. Here check the agreement between both
    # archived measurements without coupling their hashes to the current context.
    skills_path = Path(__file__).resolve().parents[1] / "app/skills"
    batches = []
    for version in ("v2", "v21"):
        history = json.loads(
            (skills_path / f"gemini-live-{version}-results.json").read_text(encoding="utf-8")
        )
        batches.append(
            [
                [(row["case"], row["input_sha256"]) for row in trial["runs"]]
                for trial in history["trials"]
            ]
        )
    original, comparison = batches
    assert [len(batch) for batch in original] == [6, 6]
    assert len({name for batch in original for name, _ in batch}) == 12
    assert comparison == original


def test_historical_measurement_logs_match_original_artifacts():
    skills_path = Path(__file__).resolve().parents[1] / "app/skills"
    digests = {
        "gemini-live-results.json": "733f84b7095bc5d06799cf137d4ed64a4c3b6512b6c19d92f2035390b9ea1520",
        "gemini-live-followup-results.json": "5d3d613ad002db77fd011838d03e73b00ebcebc852225abbe0d9caf46ded44cf",
        "gemini-live-v2-results.json": "1c52cb504110e7f66e5364b6805d4e4ec2e63e5e000f9b4116e420bf1223cca7",
        "gemini-live-v21-results.json": "a60ab713bdd7dc48b5e56e6b10cece7cc4f72839eb930eb1cca350bdacfa4117",
    }
    for filename, digest in digests.items():
        assert sha256((skills_path / filename).read_bytes()).hexdigest() == digest, filename


def test_discovery_selection_and_loading_with_presented_evidence(fixtures, contracts):
    result, observed = run(fixtures["evidence-e04"], conversation(1, next_check=1))
    first, second = observed
    assert result.catalog == (INTERVIEW_SKILL, SOCIAL_SKILL)
    assert result.selected == result.loaded == INTERVIEW_SKILL
    assert result.requests == 2
    assert all(description and not active for description, active in first["catalog"].values())
    assert first["tools"] == {"load_capability"}
    assert "믿음이 바뀌었다고 답할 때" not in first["instructions"] + first["loaded_body"]
    assert second["catalog"][INTERVIEW_SKILL][1] and not second["catalog"][SOCIAL_SKILL][1]
    assert "믿음이 바뀌었다고 답할 때" in second["loaded_body"]
    assert "19시 통화 기록" in result.value["utterance"]
    assert result.value["basisRefs"] == [{"type": "evidence", "id": "E04"}]
    contracts.validate("agent", "InterviewResponse", result.value)


def test_interview_expression_uses_presented_evidence_without_creating_a_statement(fixtures):
    def choose(prompt):
        material = next(
            row for row in prompt["expression_materials"] if row["focus"] == "verification"
        )
        return conversation(
            purpose="reflect",
            expression_plan={"material": material["id"], "focus": material["focus"]},
        )

    result, _ = run(fixtures["evidence-e04"], choose)
    assert result.requests == 2
    assert result.value["status"] == "proposed"
    assert "19시 통화 기록" in result.value["utterance"]
    assert result.value["basisRefs"] == [{"type": "evidence", "id": "E04"}]
    assert "statementCandidateId" not in result.value


def test_social_skill_adapts_to_directional_trust_and_pressure(fixtures, contracts, low_trust_case):
    npc_id = fixtures["share-trust"].principal.npc_id

    def choose(prompt):
        if prompt["pressure"] >= 50:
            return {"candidate": None, "reason": "pressure"}
        [share] = prompt["candidates"]
        recipient = share["candidate"]["recipientNpcId"]
        [relationship] = [
            row
            for row in prompt["relationships"]
            if row["fromNpcId"] == npc_id and row["toActorId"] == recipient
        ]
        if relationship["trust"] < 60:
            return {"candidate": None, "reason": "low_trust"}
        return {"candidate": 1, "reason": "sufficient_trust"}

    trust, _ = run(fixtures["share-trust"], choose)
    assert trust.loaded == SOCIAL_SKILL
    assert trust.value["decision"]["candidate"]["recipientNpcId"] == "seonwoo"
    contracts.validate("agent", "SkillOutput", trust.value)
    assert trust.action is None
    for case, reason in [
        (fixtures["share-pressure"], "pressure"),
        (fixtures["share-high-pressure-only"], "pressure"),
        (low_trust_case, "low_trust"),
    ]:
        result, observed = run(case, choose)
        assert result.loaded == SOCIAL_SKILL
        assert result.result_source == "model"
        assert result.value["decision"] == {"decision": "withhold", "reason": reason}
        assert observed[-1]["prompt"]["candidates"][0]["blocked"] is None


@pytest.mark.parametrize(
    "name", ["evidence-e04", "share-trust", "after-transfer", "final-reaction"]
)
def test_current_skill_prompt_uses_all_outgoing_session_relationships(fixtures, contracts, name):
    case = fixtures[name]
    principal = case.principal
    session = NpcSession(
        principal.session_id, case.context["interview"]["caseVersion"], contracts=contracts
    )
    expected = {
        target: session.get_relationship(
            principal,
            session_id=principal.session_id,
            npc_id=principal.npc_id,
            target_actor_id=target,
        )
        for target in {"taeseok", "haewon", "seonwoo", "yeojin", "investigator"}
        - {principal.npc_id}
    }
    if case.task == "ending":
        assert case.event_or_ending["relationships"] == case.context["relationships"]
    choice = (
        {"candidate": 1, "reason": "sufficient_trust"}
        if case.task == "autonomy"
        else conversation(purpose="clarify")
    )
    result, observed = run(case, choice)
    assert result.result_source == "model"
    rows = observed[-1]["prompt"]["relationships"]
    assert len(rows) == len(expected)
    assert {row["toActorId"]: row for row in rows} == expected


def test_verified_share_effect_refreshes_receiver_and_ending_context(contracts, monkeypatch):
    apply = NpcSession.apply_game_event

    def apply_approved_share(session, event):
        share = event["payload"]
        source = share["originSourceRef"]
        signal = VerifiedRelationshipSignal(
            share["recipientNpcId"],
            share["senderNpcId"],
            RelationshipSignalKind.HELPFUL_SHARE,
            "/".join((source["type"], source["id"], share["fragmentId"])),
        )
        return apply(session, event, relationship_signals=[signal])

    monkeypatch.setattr(NpcSession, "apply_game_event", apply_approved_share)
    current = {case.name: case for case in cases(contracts)}
    before = current["before-transfer"].context["relationships"]
    after = current["after-transfer"].context["relationships"]
    event = current["after-receipt-action"].event_or_ending
    sender = event["payload"]["senderNpcId"]
    assert after == [
        {**row, "trust": row["trust"] + 4} if row["toActorId"] == sender else row for row in before
    ]
    assert current["final-reaction-before"].event_or_ending["relationships"] == before
    ending = current["final-reaction"]
    assert ending.event_or_ending["relationships"] == after
    _, observed = run(ending, conversation(purpose="clarify"))
    assert observed[-1]["prompt"]["relationships"] == after


def test_only_approved_event_changes_receiver_memory_and_followup(fixtures):
    before_case, after_case = fixtures["before-transfer"], fixtures["after-transfer"]
    before_memories = before_case.context["memories"]
    assert before_case.principal == after_case.principal
    assert before_case.focus_refs == after_case.focus_refs
    assert before_case.context == {**after_case.context, "memories": before_memories}
    assert after_case.context["memories"][:-1] == before_memories

    def choose(prompt):
        for row in prompt["sources"]:
            if row["kind"] == "transmitted" and row["relatedToQuestion"]:
                return conversation(row["number"], next_check=row["number"])
        return conversation(purpose="clarify")

    before, before_trace = run(before_case, choose)
    after, after_trace = run(after_case, choose)
    assert "E04" not in json.dumps(before_trace[-1]["prompt"], ensure_ascii=False)
    [new_source] = [row for row in after_trace[-1]["prompt"]["sources"] if row["relatedToQuestion"]]
    assert new_source["origin"]["id"] == "E04"
    assert new_source["sourceActorId"] == "haewon"
    assert new_source["receivedGameMinute"] == 861
    assert new_source["direct"] is False
    assert (before.judgment, after.judgment) == ("clarify", "cross_check")
    assert before.value["utterance"] != after.value["utterance"]
    [receipt] = [
        row
        for row in after_case.context["memories"]
        if row["receivedEventId"] and row["originSourceRef"] == {"type": "evidence", "id": "E04"}
    ]
    assert after.basis == {"type": "memory", "id": receipt["memoryId"]}
    assert not after.value["basisRefs"]
    assert "통화 기록" not in after.value["utterance"]


@pytest.mark.parametrize("case_name", ["after-transfer", "free-question"])
def test_ground_provenance_is_resolved_without_model_echo(fixtures, case_name):
    def choose(prompt):
        source = next(row for row in prompt["sources"] if row.get("origin", {}).get("id") == "E04")
        assert source["kind"] == "transmitted" and not source["direct"]
        return conversation(source["number"], next_check=source["number"])

    case = fixtures[case_name]
    result, _ = run(case, choose)
    received = case.context["memories"][-1]
    assert received["receivedEventId"]
    assert result.acceptance == "full" and result.result_source == "model"
    assert "reason" not in result.plan and "stance" not in result.plan
    assert result.basis == result.next_check == {"type": "memory", "id": received["memoryId"]}
    assert not result.value["basisRefs"]


def test_known_but_unrelated_memory_cannot_answer_a_scoped_question(fixtures):
    def choose(prompt):
        source = next(row for row in prompt["sources"] if row["kind"] == "transmitted")
        assert not source["relatedToQuestion"]
        return conversation(source["number"], purpose="answer", certainty="supported")

    result, _ = run(fixtures["before-transfer"], choose)
    assert result.result_source == "host_fallback"
    assert result.failure == "unrelated_source"
    assert not result.basis_refs


@pytest.mark.parametrize("purpose", ["answer", "cross_check"])
def test_free_question_can_use_a_relevant_public_statement(fixtures, purpose):
    case = fixtures["free-question"]
    [record] = fixtures["final-reaction-published"].event_or_ending["visibleStatements"]
    private = {
        **record,
        "statementId": "st-private",
        "visibility": {"kind": "npc", "npcIds": [case.principal.npc_id]},
        "text": "PRIVATE_STATEMENT_CANARY",
    }

    def choose(prompt):
        [source] = [row for row in prompt["sources"] if row["kind"] == "visible_statement"]
        assert source["summary"] == record["text"] and source["publicExcerptAvailable"]
        assert "PRIVATE_STATEMENT_CANARY" not in json.dumps(prompt)
        number = source["number"]
        if purpose == "answer":
            return {
                **conversation(number, purpose=purpose, public_excerpt=number),
                "question_intent": "fact",
            }
        return {
            **conversation(number, purpose=purpose, next_check=number),
            "question_intent": "fact",
        }

    skills, observed = scripted(choose)
    result = asyncio.run(
        skills.interview(case.principal, case.context, public_statements=(record, private))
    )
    assert result.requests == len(observed) == 2
    assert "사실 질문의 답변을 `exchange`로 대신하지 않는다" in observed[-1]["loaded_body"]
    assert result.value["basisRefs"] == [{"type": "statement", "id": record["statementId"]}]
    assert "statementCandidateId" not in result.value
    line = result.value["utterance"]
    assert (record["text"] if purpose == "answer" else "공식 진술") in line


@pytest.mark.parametrize("intent", ["fact", "follow_up"])
@pytest.mark.parametrize("scope", ["grounded", "unrelated", "ungrounded", "private"])
def test_free_question_delivers_public_meaning_plan(fixtures, intent, scope):
    case = fixtures["free-question"]
    [record] = fixtures["final-reaction-published"].event_or_ending["visibleStatements"]
    record = {
        **record,
        "statementId": "st-protection-test",
        "speakerNpcId": case.principal.npc_id,
    }
    if scope == "private":
        record["visibility"] = {"kind": "npc", "npcIds": [case.principal.npc_id]}
        record["text"] = "PRIVATE_STATEMENT_CANARY"

    def choose(prompt):
        matches = [row for row in prompt["expression_materials"] if row["focus"] == "meaning"]
        if scope == "grounded" or scope == "ungrounded":
            [material] = matches
            number = material["source"]
        else:
            assert not matches
            number = next(
                (row["number"] for row in prompt["sources"] if row["kind"] == "visible_statement"),
                len(prompt["sources"]) + 1,
            )
        return conversation(
            number if scope == "grounded" else None,
            purpose="answer",
            question_intent=intent,
            expression_plan={"material": f"source-{number}", "focus": "meaning"},
        )

    skills, observed = scripted(choose)
    focus = ({"type": "evidence", "id": "E04"},) if scope == "unrelated" else None
    result = asyncio.run(
        skills.interview(case.principal, case.context, public_statements=[record], focus_refs=focus)
    )
    assert result.requests == len(observed) == 2
    assert "statementCandidateId" not in result.value
    if scope == "grounded":
        assert result.judgment == "answer"
        assert record["text"] in result.value["utterance"]
        assert result.value["basisRefs"] == [{"type": "statement", "id": record["statementId"]}]
    else:
        assert result.judgment == "defer"
        assert record["text"] not in result.value["utterance"]
        assert not result.value["basisRefs"]


@pytest.mark.parametrize("purpose", ["answer", "cross_check"])
def test_factual_verification_uses_grounded_evidence(fixtures, purpose):
    case = fixtures["evidence-e04"]
    evidence = case.context["interview"]["presentedEvidence"]
    source = runtime._presented_source(evidence)
    view = DecisionContext(case.context["profile"], [], 0, sources=[source])
    choice = FreeQuestionChoice(
        **conversation(
            1,
            purpose=purpose,
            question_intent="fact",
            expression_plan={"material": "source-1", "focus": "verification"},
        )
    )
    result = runtime._conversation_proposal(
        view,
        choice,
        lambda status, text, refs: {"status": status, "text": text, "basisRefs": refs},
        "proposed",
        materials=expression_materials(view, {"question"}),
        question_turns=[],
    )
    assert result.judgment == purpose
    assert result.value["basisRefs"] == [source.public_ref]
    assert (source.public_excerpt if purpose == "answer" else evidence["title"]) in result.value[
        "text"
    ]


@pytest.mark.parametrize(
    ("purpose", "phrase"),
    [
        ("clarify", "조금 더 알려"),
        ("cross_check", "확인하겠습니다"),
        ("defer", "지금 답하기 어렵"),
    ],
)
def test_free_question_without_public_material_can_continue(fixtures, purpose, phrase):
    case = fixtures["free-question"]
    context = deepcopy(case.context)
    context["memories"][-1]["summary"] = "PRIVATE_MEMORY_CANARY"

    def choose(prompt):
        assert "PRIVATE_MEMORY_CANARY" in json.dumps(prompt)
        assert all(not row.get("publicExcerptAvailable") for row in prompt["sources"])
        number = next(
            row["number"] for row in prompt["sources"] if row["summary"] == "PRIVATE_MEMORY_CANARY"
        )
        return conversation(number, purpose=purpose)

    result, observed = run(replace(case, context=context), choose)
    assert result.requests == len(observed) == 2
    assert result.value["status"] == "proposed"
    assert phrase in result.value["utterance"]
    assert "PRIVATE_MEMORY_CANARY" not in str(result.value)
    assert not result.value["basisRefs"]


@pytest.mark.parametrize("intent", [None, "exchange"])
def test_free_question_can_still_reflect_on_the_exchange(fixtures, intent):
    result, observed = run(
        fixtures["free-question"],
        conversation(
            purpose="reflect",
            question_intent=intent,
            expression_plan={"material": "action-question", "focus": "exchange"},
        ),
    )
    assert result.requests == len(observed) == 2
    assert result.value["utterance"].startswith("그 질문요.")
    assert not result.value["basisRefs"]


@pytest.mark.parametrize("text", ["한지우에 대해서 아시나요?", "왜 자수 하셨나요?"])
def test_factual_question_does_not_accept_exchange_as_answer(fixtures, text):
    case = fixtures["free-question"]
    context = deepcopy(case.context)
    context["interview"]["action"]["text"] = text
    result, observed = run(
        replace(case, context=context),
        {
            **conversation(
                purpose="answer",
                expression_plan={"material": "action-question", "focus": "exchange"},
            ),
            "question_intent": "fact",
        },
    )
    assert result.requests == len(observed) == 2
    assert result.judgment == "defer" and result.value["status"] == "proposed"
    assert "지금" in result.value["utterance"] and "어렵" in result.value["utterance"]
    assert text not in result.value["utterance"]
    assert not result.value["basisRefs"]


def test_follow_up_uses_previous_turn_and_does_not_repeat_clarification(fixtures):
    case = fixtures["free-question"]
    context = deepcopy(case.context)
    interview = context["interview"]
    interview["action"]["text"] = "한지우에 대해 아시나요?"
    clarify = {
        **conversation(purpose="clarify"),
        "question_intent": "fact",
        "clarify_target": "event",
    }
    first, _ = run(replace(case, context=context), clarify)
    assert "어떤 일을" in first.value["utterance"]
    interview["previousTurns"] = [
        {
            "eventId": "previous-question",
            "sourceId": case.principal.npc_id,
            "gameMinute": interview["gameMinute"],
            "kind": "testimony",
            "intent": "question",
            "question": interview["action"]["text"],
            "presentedEvidenceId": None,
            "text": first.value["utterance"],
        }
    ]
    interview["action"]["text"] = "한지우를 아냐고요."

    def choose(prompt):
        [previous] = prompt["recent_turns"]
        assert previous["question"] == "한지우에 대해 아시나요?"
        assert previous["text"] == first.value["utterance"]
        return {**clarify, "question_intent": "follow_up"}

    result, observed = run(replace(case, context=context), choose)
    assert result.requests == len(observed) == 2
    assert result.judgment == "defer"
    assert result.value["utterance"] != first.value["utterance"]
    assert not result.value["basisRefs"]


def test_factual_question_keeps_private_check_target_out_of_reply(fixtures):
    case = fixtures["free-question"]
    context = deepcopy(case.context)
    context["memories"][-1]["summary"] = "PRIVATE_NEXT_CHECK_CANARY"

    def choose(prompt):
        source = next(
            row for row in prompt["sources"] if row["summary"] == "PRIVATE_NEXT_CHECK_CANARY"
        )
        return conversation(source["number"], question_intent="fact", next_check=source["number"])

    result, _ = run(replace(case, context=context), choose)
    assert result.judgment == "defer"
    assert result.value["status"] == "proposed"
    assert "PRIVATE_NEXT_CHECK_CANARY" not in result.value["utterance"]
    assert not result.value["basisRefs"]


def test_claim_can_cite_multiple_sources_with_different_roles(fixtures):
    before = fixtures["before-transfer"]
    context = deepcopy(before.context)
    evidence = fixtures["evidence-e04"].context["interview"]["presentedEvidence"]
    context["interview"]["presentedEvidence"] = evidence
    context["interview"]["action"] = {
        "type": "present_evidence",
        "npcId": before.principal.npc_id,
        "evidenceId": evidence["id"],
    }

    def choose(prompt):
        presented, *_ = prompt["sources"]
        confession_report = next(row for row in prompt["sources"] if row["kind"] == "transmitted")
        observation = next(
            row for row in prompt["sources"] if row["kind"] == "direct" and "살아" in row["summary"]
        )
        return conversation(
            claim=confession_report["number"],
            next_check=presented["number"],
            certainty="supported",
            grounds=[
                {"source": presented["number"], "relation": "contradicts"},
                {"source": observation["number"], "relation": "context"},
            ],
        )

    skills, _ = scripted(choose)
    result = asyncio.run(skills.interview(before.principal, context))
    assert result.result_source == "model"
    assert result.basis_refs[0] == result.next_check == {"type": "evidence", "id": "E04"}
    assert result.basis_refs[1]["type"] == result.claim["type"] == "memory"
    assert result.basis_refs[1] != result.claim
    assert result.value["basisRefs"] == [{"type": "evidence", "id": "E04"}]
    assert [row["relation"] for row in result.plan["grounds"]] == [
        "contradicts",
        "context",
    ]


@pytest.mark.parametrize("npc_id", ["taeseok", "yeojin", "haewon", "seonwoo"])
def test_common_skill_does_not_supply_unseen_case_evidence(fixtures, contracts, npc_id):
    interview = {**fixtures["before-transfer"].context["interview"], "npcId": npc_id}
    interview["action"] = {
        "type": "question",
        "npcId": npc_id,
        "text": "무엇을 확인했나요?",
    }
    principal = NpcPrincipal(interview["sessionId"], npc_id)
    state = NpcSession(principal.session_id, interview["caseVersion"], contracts=contracts)
    skills, observed = scripted(conversation(purpose="clarify"))
    result = asyncio.run(skills.interview(principal, state.context(principal, interview)))
    assert result.result_source == "model"
    sent = json.dumps(observed[-1]["prompt"], ensure_ascii=False) + observed[-1]["loaded_body"]
    assert all(evidence_id not in sent for evidence_id in ("E04", "E05", "E09", "E12"))
    assert "19시 생존" not in sent


def test_social_comparisons_vary_trust_and_pressure_independently(fixtures, low_trust_case):
    baseline = fixtures["share-trust"]
    low_trust = low_trust_case
    high_pressure = fixtures["share-high-pressure-only"]
    assert baseline.principal == low_trust.principal == high_pressure.principal
    assert baseline.event_or_ending == low_trust.event_or_ending == high_pressure.event_or_ending
    [candidate] = baseline.context["shareCandidates"]
    assert low_trust.context == {
        **baseline.context,
        "relationships": [
            {**row, "trust": 35} if row["toActorId"] == candidate["recipientNpcId"] else row
            for row in baseline.context["relationships"]
        ],
    }
    assert high_pressure.context == {**baseline.context, "pressure": 80}


def test_reconsideration_requires_revised_belief_after_both_official_findings(fixtures, contracts):
    case = fixtures["evidence-e04"]
    interview = deepcopy(case.context["interview"])
    npc_id = "taeseok"
    interview.update(npcId=npc_id, locationId="square", presentedEvidence=None)
    interview["action"] = {
        "type": "question",
        "npcId": npc_id,
        "text": "생각이 달라졌나요?",
    }
    principal = NpcPrincipal(interview["sessionId"], npc_id)
    session = NpcSession(principal.session_id, interview["caseVersion"], contracts=contracts)

    def choose(prompt):
        for row in prompt["sources"]:
            if row["kind"] == "revised_belief":
                return conversation(row["number"], purpose="reconsider")
        return conversation(purpose="clarify")

    results = []
    for index, evidence_id, finding in (
        (1, "E05", "clinic-alibi-confirmed"),
        (2, "E12", "earlier-injury-ruled-out"),
    ):
        event = deepcopy(case.context["interview"])
        event = {
            "eventId": f"test-{index}",
            "requestId": f"r-test-{index}",
            "sessionId": event["sessionId"],
            "type": "player_action_applied",
            "sequence": index,
            "gameMinute": 840 + index,
            "recordedAt": "2026-12-01T00:00:00Z",
            "causationEventId": None,
            "payload": {
                "action": {
                    "type": "present_evidence",
                    "npcId": npc_id,
                    "evidenceId": evidence_id,
                }
            },
        }
        session.apply_game_event(
            event,
            [
                {
                    "ownerNpcId": npc_id,
                    "sourceActorId": "investigator",
                    "fragmentId": evidence_id,
                    "kind": "official_record",
                    "originSourceRef": {"type": "evidence", "id": evidence_id},
                    "summary": "공식 회신을 확인했다.",
                    "visibility": {"kind": "npc", "npcIds": [npc_id]},
                    "finding": finding,
                }
            ],
        )
        before = session.snapshot()
        skills, _ = scripted(choose)
        result = asyncio.run(skills.interview(principal, session.context(principal, interview)))
        assert session.snapshot() == before
        results.append(result.judgment)
    assert results == ["clarify", "reconsider"]
    assert len(result.basis_refs) == 2


@pytest.mark.parametrize("target", ["memory", "belief", "relationship", "server_memory", "session"])
def test_wrong_owner_or_server_scope_is_rejected_before_model(fixtures, target):
    case = fixtures["after-transfer"]
    context = deepcopy(case.context)
    principal = case.principal
    if target == "memory":
        context["memories"][0]["ownerNpcId"] = "haewon"
    elif target == "belief":
        context["beliefs"][0]["ownerNpcId"] = "haewon"
    elif target == "relationship":
        context["relationships"][0]["fromNpcId"] = "haewon"
    elif target == "server_memory":
        context["memories"][0]["visibility"] = {"kind": "server"}
    else:
        principal = NpcPrincipal("another-session", principal.npc_id)
    skills, observed = scripted({})
    with pytest.raises(ContractError) as error:
        asyncio.run(skills.interview(principal, context))
    assert error.value.code == ("SESSION_MISMATCH" if target == "session" else "FORBIDDEN")
    assert not observed


@pytest.mark.parametrize(
    ("output", "tool", "failure"),
    [
        ({"stance": "verify", "basis": 1}, "submit_judgment", "invalid_judgment"),
        (
            conversation(999),
            "submit_judgment",
            "unknown_source_number",
        ),
        (
            conversation(1, purpose="reconsider"),
            "submit_judgment",
            "inconsistent_belief",
        ),
        (
            conversation(999, certainty="PRIVATE_CANARY"),
            "submit_judgment",
            "unknown_source_number",
        ),
        (
            conversation(grounds="invalid", certainty="invalid"),
            "submit_judgment",
            "invalid_judgment",
        ),
        (conversation(claim=999), "submit_judgment", "unknown_source_number"),
        (conversation(next_check=999), "submit_judgment", "unknown_source_number"),
        (conversation(public_excerpt=999), "submit_judgment", "unknown_source_number"),
        (conversation(verdict="bad"), "submit_judgment", "invalid_judgment"),
        (
            conversation(text="PRIVATE_CANARY"),
            "submit_judgment",
            "invalid_judgment",
        ),
        ({"verdict": "bad"}, "update_case_fact", "unexpected_tool"),
        (ModelHTTPError(429, "mock"), "submit_judgment", "rate_limited"),
        (TimeoutError(), "submit_judgment", "timeout"),
    ],
)
def test_bad_output_or_failure_falls_back_without_retries(fixtures, output, tool, failure):
    result, observed = run(fixtures["evidence-e04"], output, name=tool)
    assert result.failure == failure
    assert result.result_source == "host_fallback"
    assert result.acceptance is None and not result.model_withhold
    assert result.value["status"] == "fallback"
    assert not result.value["basisRefs"]
    assert "PRIVATE_CANARY" not in json.dumps(result.value)
    assert result.action is None
    assert len(observed) == result.requests == 2


@pytest.mark.parametrize(
    ("first", "failure"),
    [
        (response("submit_judgment", {}), "skill_not_selected"),
        (response("load_capability", {"id": SOCIAL_SKILL}), "wrong_skill"),
    ],
)
def test_no_answer_before_the_correct_skill_loads(fixtures, first, failure):
    result, observed = run(fixtures["evidence-e04"], {}, first=first)
    assert result.failure == failure
    assert len(observed) == 1
    assert result.loaded is None


def test_missing_skills_does_not_call_model(fixtures, tmp_path):
    _, observed = scripted({})
    model = FunctionModel(lambda *_: observed.append("called"))
    case = fixtures["evidence-e04"]
    skills = GameSkills(model, workspace=LocalWorkspaceBackend(Path(tmp_path)))
    result = asyncio.run(case.run(skills))
    assert result.failure == "skill_unavailable"
    assert not observed
    assert result.requests == 0


@pytest.mark.parametrize(
    ("case_name", "choice", "expected"),
    [
        (
            "share-trust",
            {"candidate": 3, "reason": "sufficient_trust"},
            "unknown_candidate",
        ),
        (
            "share-pressure",
            {"candidate": 1, "reason": "sufficient_trust"},
            "share",
        ),
        ("share-trust", {"candidate": 2, "reason": "goal_alignment"}, "act"),
        ("share-pressure", {"candidate": 2, "reason": "goal_alignment"}, "act"),
        ("share-trust", {"candidate": None, "reason": "low_trust"}, "withhold"),
        ("share-trust", {"reason": "low_trust"}, "invalid_judgment"),
        ("share-trust", {"candidate": False}, "invalid_judgment"),
        ("share-trust", {"candidate": 0}, "invalid_judgment"),
        (
            "share-trust",
            {"candidate": 2, "action": {"type": "move", "locationId": "archive"}},
            "invalid_judgment",
        ),
    ],
)
def test_authorized_actions_and_share_candidates(fixtures, case_name, choice, expected):
    case = fixtures[case_name]
    skills, observed = scripted(choice)
    candidate = {"type": "offer_evidence", "evidenceId": "E08"}
    result = asyncio.run(
        skills.autonomy(
            case.principal,
            case.context,
            case.event_or_ending,
            action_candidates=(candidate,),
        )
    )
    assert len(observed) == 2
    assert [(row["number"], row["kind"]) for row in observed[-1]["prompt"]["candidates"]] == [
        (1, "share"),
        (2, "action"),
    ]
    if expected not in {"share", "act", "withhold"}:
        assert result.failure == expected
        assert result.acceptance is None and not result.model_withhold
        assert result.action is None and result.result_source == "host_fallback"
        assert result.value["decision"]["decision"] == "withhold"
    else:
        assert result.failure is None and result.acceptance == "full"
        assert result.result_source == "model" and result.judgment == expected
        assert result.model_withhold is (expected == "withhold")
        assert result.action == (candidate if expected == "act" else None)
        assert result.value["decision"]["decision"] == (
            "share" if expected == "share" else "withhold"
        )


@pytest.mark.parametrize("case_name", ["before-transfer-action", "after-transfer-action"])
@pytest.mark.parametrize(
    ("reason", "issue"),
    [
        ("goal_alignment", "invalid_withhold_reason"),
        ({"text": "PRIVATE_CANARY"}, "invalid_reason"),
    ],
)
def test_optional_reason_does_not_change_explicit_model_withhold(
    fixtures, case_name, reason, issue
):
    result, _ = run(fixtures[case_name], {"candidate": None, "reason": reason})
    assert result.result_source == "model" and result.acceptance == "partial"
    assert result.model_withhold and result.judgment == "withhold" and result.action is None
    assert result.expression_issue == issue and result.failure is None and result.reason is None
    assert result.plan == {"candidate": None}
    assert result.value["decision"] == {"decision": "withhold", "reason": "unavailable"}


def test_optional_reason_does_not_replace_model_action(fixtures):
    case = fixtures["after-receipt-action"]
    result, _ = run(case, {"candidate": 2, "reason": "pressure"})
    assert result.result_source == "model" and result.acceptance == "partial"
    assert result.judgment == "act" and not result.model_withhold
    assert result.action == case.action_candidates[1]
    assert result.plan == {"candidate": 2} and result.expression_issue == "invalid_action_reason"


def test_model_defer_and_optional_certainty_error_are_recorded_independently(fixtures):
    result, _ = run(fixtures["before-transfer"], conversation(purpose="defer", certainty=5))
    assert result.model_withhold and result.result_source == "model"
    assert result.acceptance == "partial" and result.expression_issue == "invalid_certainty"
    assert result.plan == {"purpose": "defer", "grounds": []}
    assert result.value["status"] == "proposed"


def test_ending_returns_server_id_and_no_private_content(fixtures, contracts):
    case = fixtures["final-reaction"]
    ending = {**case.event_or_ending, "investigationSummary": "PRIVATE_CANARY"}
    skills, observed = scripted(conversation(1))
    result = asyncio.run(skills.ending(case.principal, case.context, ending))
    assert result.value["verdictId"] == ending["verdictId"]
    assert result.value["status"] == "generated"
    assert result.value["basisRefs"] == []
    assert result.action is None
    assert "PRIVATE_CANARY" not in json.dumps(observed[-1]["prompt"])
    assert "ending" not in observed[-1]["prompt"]
    assert "verdictId" not in observed[-1]["prompt"]
    contracts.validate("game", "EndingReaction", result.value)


def test_ending_reaction_changes_with_memory_under_same_verdict(fixtures):
    before = fixtures["before-transfer"]
    after = fixtures["final-reaction"]
    ending = after.event_or_ending
    without_memory = {**ending, "memoryRefs": []}

    def choose(prompt):
        if prompt["sources"]:
            return conversation(1)
        return conversation(purpose="clarify")

    skills, _ = scripted(choose)
    first = asyncio.run(skills.ending(before.principal, before.context, without_memory))
    second, _ = run(after, choose)
    assert first.value["status"] == second.value["status"] == "generated"
    assert first.value["verdictId"] == second.value["verdictId"] == ending["verdictId"]
    assert first.value["text"] != second.value["text"]
    assert not first.value["basisRefs"] and not second.value["basisRefs"]


def test_ending_expression_changes_meaning_under_the_same_purpose(fixtures):
    history = fixtures["final-reaction-published"]
    context = deepcopy(history.context)
    context["interview"]["previousTurns"] = [
        {
            "eventId": "approved-turn",
            "sourceId": history.principal.npc_id,
            "gameMinute": 860,
            "kind": "testimony",
            "intent": "persuade",
            "question": "PLAYER_CANARY",
            "presentedEvidenceId": None,
            "text": "대답했습니다.",
        }
    ]

    def choose(focus):
        def respond(prompt):
            material = next(row for row in prompt["expression_materials"] if row["focus"] == focus)
            return conversation(
                purpose="reflect", expression_plan={"material": material["id"], "focus": focus}
            )

        skills, observed = scripted(respond)
        result = asyncio.run(skills.ending(history.principal, context, history.event_or_ending))
        assert result.requests == 2 and result.judgment == "reflect"
        assert result.value["status"] == "generated"
        assert "PLAYER_CANARY" not in json.dumps(observed[-1]["prompt"])
        return result.value

    (statement,) = history.event_or_ending["visibleStatements"]
    record = choose("meaning")
    exchange = choose("exchange")
    assert "제가 했던 말" in record["text"]
    assert statement["text"] not in record["text"]
    assert "나눴던 얘기" in exchange["text"]
    assert statement["text"] not in exchange["text"]
    assert record["basisRefs"] == [{"type": "statement", "id": statement["statementId"]}]
    assert exchange["basisRefs"] == []
    assert record["verdictId"] == exchange["verdictId"] == history.event_or_ending["verdictId"]


@pytest.mark.parametrize(
    ("npc_id", "interview_voice", "ending_voice", "exchange_voice"),
    [
        ("taeseok", "하나씩 맞춰 보죠.", "좀 더 곱씹어 볼게요.", "그냥 넘기긴 어렵네요."),
        (
            "yeojin",
            "확인할 수 있는 데부터 보죠.",
            "어디까지 믿을 수 있을지 생각해 봐야겠네요.",
            "생각해 볼 만하네요.",
        ),
        ("haewon", "어디가 눈에 띄는지 같이 볼래요?", "자꾸 마음에 걸리네요.", "저도 듣고 있어요."),
        (
            "seonwoo",
            "서두르지 말고 같이 살펴볼까요?",
            "생각이 조금 더 필요할 것 같아요.",
            "저도 마음에 두고 있어요.",
        ),
    ],
)
def test_case_01_voice_across_interview_and_ending(
    fixtures, contracts, npc_id, interview_voice, ending_voice, exchange_voice
):
    case = fixtures["evidence-e04"]
    session = case.principal.session_id
    principal = NpcPrincipal(session, npc_id)
    interview = deepcopy(case.context["interview"])
    interview["npcId"] = interview["action"]["npcId"] = npc_id
    interview["previousTurns"] = []
    state = NpcSession(session, interview["caseVersion"], contracts=contracts)

    def choose(focus):
        def respond(prompt):
            material = next(row for row in prompt["expression_materials"] if row["focus"] == focus)
            return conversation(
                purpose="reflect", expression_plan={"material": material["id"], "focus": focus}
            )

        return scripted(respond)

    skills, _ = choose("verification")
    response = asyncio.run(skills.interview(principal, state.context(principal, interview)))
    assert response.requests == 2 and response.value["status"] == "proposed"
    assert response.value["utterance"] == f"‘19시 통화 기록’이요? {interview_voice}"
    assert "statementCandidateId" not in response.value

    history = fixtures["final-reaction-published"]
    ending = deepcopy(history.event_or_ending)
    ending["npcId"], ending["memoryRefs"], ending["relationships"] = npc_id, [], []
    (statement,) = ending["visibleStatements"]
    statement["speakerNpcId"] = "haewon"
    statement["text"] = "APPROVED_QUOTE"
    interview["previousTurns"] = [
        {
            "eventId": "approved-turn",
            "sourceId": npc_id,
            "gameMinute": 860,
            "kind": "testimony",
            "intent": "persuade",
            "question": "PLAYER_CANARY",
            "presentedEvidenceId": None,
            "text": "대답했습니다.",
        }
    ]
    context = state.context(principal, interview)
    speaker = "제가 했던 말" if npc_id == "haewon" else "윤해원 씨 말"
    for focus, line in (
        ("meaning", f"{speaker}, {ending_voice}"),
        ("exchange", f"나눴던 얘기요. {exchange_voice}"),
    ):
        skills, _ = choose(focus)
        reaction = asyncio.run(skills.ending(principal, context, ending))
        assert reaction.requests == 2 and reaction.value["status"] == "generated"
        assert reaction.value["verdictId"] == ending["verdictId"]
        assert reaction.value["text"] == line


@pytest.mark.parametrize(
    "variant", ["private", "private-memory", "absent", "wrong-focus", "bad-schema"]
)
def test_ending_discards_only_unsafe_expression_plan(fixtures, variant):
    history = fixtures["final-reaction-published"]
    ending = deepcopy(history.event_or_ending)
    (statement,) = ending["visibleStatements"]
    if variant != "wrong-focus":
        statement["visibility"] = {"kind": "npc", "npcIds": [history.principal.npc_id]}
        statement["text"] = "PRIVATE_CANARY"

    def choose(prompt):
        kind = "transmitted" if variant == "private-memory" else "visible_statement"
        source = next(row for row in prompt["sources"] if row["kind"] == kind)
        assert bool(prompt["expression_materials"]) == (variant == "wrong-focus")
        plan = {"material": f"source-{source['number']}", "focus": "meaning"}
        if variant == "absent":
            plan["material"] = "action-persuade"
        elif variant == "wrong-focus":
            plan["focus"] = "exchange"
        elif variant == "bad-schema":
            plan["text"] = "PRIVATE_CANARY"
        return conversation(purpose="reflect", expression_plan=plan)

    skills, _ = scripted(choose)
    result = asyncio.run(skills.ending(history.principal, history.context, ending))
    assert result.result_source == "model" and result.acceptance == "partial"
    assert result.expression_issue == "invalid_expression_plan"
    assert result.value["status"] == "generated" and result.value["basisRefs"] == []
    assert "PRIVATE_CANARY" not in json.dumps(result.value)
    assert statement["text"] not in result.value["text"]


def test_ending_rejects_absent_memory_reference(fixtures):
    case = fixtures["final-reaction"]
    skills, observed = scripted({})
    ending = {**case.event_or_ending, "memoryRefs": ["haewon-private"]}
    with pytest.raises(ContractError, match="문맥"):
        asyncio.run(skills.ending(case.principal, case.context, ending))
    assert not observed


def test_same_verdict_can_refer_to_an_approved_statement_from_investigation(fixtures):
    case = fixtures["final-reaction"]
    history = fixtures["final-reaction-published"]
    [statement] = history.event_or_ending["visibleStatements"]
    assert history.context == case.context
    assert history.event_or_ending == {
        **case.event_or_ending,
        "visibleStatements": [statement],
    }

    def choose(prompt):
        for source in prompt["sources"]:
            if source["kind"] == "visible_statement" and source["publicExcerptAvailable"]:
                return conversation(
                    source["number"],
                    purpose="reflect",
                    public_excerpt=source["number"],
                )
        return conversation(1)

    plain, _ = run(case, choose)
    published, _ = run(history, choose)
    assert (
        published.value["verdictId"]
        == plain.value["verdictId"]
        == case.event_or_ending["verdictId"]
    )
    assert statement["text"] not in plain.value["text"]
    assert statement["text"] in published.value["text"]
    assert published.value["basisRefs"] == [{"type": "statement", "id": statement["statementId"]}]
    assert published.action is None


@pytest.mark.parametrize("case_name", ["final-reaction", "final-reaction-published"])
def test_ending_can_drop_overcertainty_and_keep_grounded_reaction(fixtures, case_name):
    def choose(prompt):
        public = next(
            (row for row in prompt["sources"] if row.get("publicExcerptAvailable")),
            None,
        )
        return conversation(
            purpose="reflect",
            certainty="supported",
            grounds=[
                {"source": source["number"], "relation": "supports"} for source in prompt["sources"]
            ],
            **({"public_excerpt": public["number"]} if public else {}),
        )

    case = fixtures[case_name]
    partial, _ = run(case, choose)
    full, _ = run(case, lambda prompt: {**choose(prompt), "certainty": "tentative"})
    assert partial.result_source == full.result_source == "model"
    assert (partial.acceptance, full.acceptance) == ("partial", "full")
    assert partial.expression_issue == "unsupported_certainty"
    assert partial.value == full.value and partial.basis_refs == full.basis_refs
    assert partial.value["verdictId"] == case.event_or_ending["verdictId"]
    assert "ending" not in partial.value and "certainty" not in partial.plan


@pytest.mark.parametrize("action_type", ["request_meeting", "publish_statement"])
def test_received_event_supports_more_than_one_authorized_followup(fixtures, action_type):
    case = fixtures["after-receipt-action"]

    def choose(prompt):
        [received] = prompt["received_sources"]
        source = prompt["sources"][received - 1]
        assert source["kind"] == "transmitted" and source["sourceActorId"] == "haewon"
        assert source["origin"]["id"] == "E04"
        assert {row["candidate"]["type"] for row in prompt["candidates"]} == {
            "request_meeting",
            "publish_statement",
        }
        choice = next(
            row for row in prompt["candidates"] if row["candidate"]["type"] == action_type
        )
        return {
            "reason": "goal_alignment",
            "candidate": choice["number"],
            "grounds": [{"source": received, "relation": "context"}],
        }

    saved = deepcopy(case.context)
    result, _ = run(case, choose)
    assert result.action["type"] == action_type and result.result_source == "model"
    assert result.basis_refs[0]["type"] == "memory"
    assert case.context == saved


def test_unapplied_receipt_cannot_inject_shared_event_text(fixtures):
    case = fixtures["after-receipt-action"]
    before = fixtures["before-transfer"]
    event = deepcopy(case.event_or_ending)
    event["payload"]["summary"] = "UNAPPROVED_CANARY"
    skills, observed = scripted({})
    result = asyncio.run(
        skills.autonomy(
            before.principal,
            before.context,
            event,
            action_candidates=case.action_candidates,
        )
    )
    assert not observed
    assert result.result_source == "host_rule"
    assert result.failure == "receipt_not_in_context"
    assert result.action is None


def test_received_information_cannot_be_rebroadcast(fixtures):
    case = fixtures["after-transfer"]
    context = deepcopy(case.context)
    incoming = next(row for row in context["memories"] if row["receivedEventId"])
    context["shareCandidates"] = [
        {
            "recipientNpcId": "haewon",
            "fragmentId": "e04",
            "sourceRef": incoming["originSourceRef"],
        }
    ]
    event = json.loads((CONTRACTS / "examples/case-01-npc.json").read_text())["approvedEvent"]
    skills, observed = scripted({"candidate": 1, "reason": "sufficient_trust"})
    result = asyncio.run(skills.autonomy(case.principal, context, event))
    assert observed[-1]["prompt"]["candidates"] == [
        {"number": 1, "kind": "share", "blocked": "uncertain_source"}
    ]
    assert result.failure == "blocked_share_source"
    assert result.acceptance is None and not result.model_withhold


def test_own_approved_action_does_not_trigger_another_action(fixtures):
    case = fixtures["share-trust"]
    event = {
        **case.event_or_ending,
        "type": "npc_action_applied",
        "payload": {
            "npcId": "haewon",
            "action": {"type": "move", "locationId": "archive"},
        },
    }
    skills, observed = scripted({})
    result = asyncio.run(
        skills.autonomy(
            case.principal,
            case.context,
            event,
            action_candidates=({"type": "move", "locationId": "office"},),
        )
    )
    assert result.failure == "recursive_event"
    assert result.action is None
    assert not observed


def test_no_authorized_candidates_needs_no_model_call(fixtures):
    case = fixtures["share-trust"]
    context = {**case.context, "shareCandidates": []}
    skills, observed = scripted({})
    result = asyncio.run(skills.autonomy(case.principal, context, case.event_or_ending))
    assert result.value["decision"] == {
        "decision": "withhold",
        "reason": "no_candidate",
    }
    assert result.action is None and not observed
    assert result.result_source == "host_rule" and not result.model_withhold


def test_private_memory_can_inform_judgment_without_being_published(fixtures):
    case = fixtures["after-transfer"]
    context = deepcopy(case.context)
    context["memories"][-1]["summary"] = "SECRET_CANARY"
    last = len(context["memories"])
    skills, observed = scripted(conversation(last))
    result = asyncio.run(skills.interview(case.principal, context))
    assert "SECRET_CANARY" in json.dumps(observed[-1]["prompt"])
    assert "secret-seonwoo-" not in json.dumps(observed[-1]["prompt"])
    assert "SECRET_CANARY" not in json.dumps(result.value)
    assert result.value["status"] == "proposed" and result.value["basisRefs"] == []


def test_private_or_transmitted_source_cannot_be_published_or_treated_as_confirmed(
    fixtures,
):
    case = fixtures["after-transfer"]

    def choose(purpose, **fields):
        def reply(prompt):
            source = next(row for row in prompt["sources"] if row["relatedToQuestion"])
            number = source["number"]
            return conversation(
                number,
                purpose=purpose,
                grounds=[{"source": number, "relation": "supports"}],
                **{
                    key: number if value == "source_number" else value
                    for key, value in fields.items()
                },
            )

        return reply

    private, _ = run(case, choose("answer", public_excerpt="source_number"))
    certainty, _ = run(case, choose("answer", certainty="supported"))
    assert private.failure == "excerpt_outside_public_scope"
    assert private.result_source == "host_fallback" and private.acceptance is None
    assert certainty.failure is None and certainty.expression_issue == "unsupported_certainty"
    assert certainty.result_source == "model" and certainty.acceptance == "partial"
    assert certainty.judgment == "answer" and certainty.plan["purpose"] == "answer"
    assert "certainty" not in certainty.plan and certainty.value["basisRefs"] == []


@pytest.mark.parametrize(
    ("case_name", "skill", "output", "body_marker"),
    [
        (
            "evidence-e04",
            INTERVIEW_SKILL,
            conversation(1, next_check=1),
            "믿음이 바뀌었다고 답할 때",
        ),
        (
            "free-question",
            INTERVIEW_SKILL,
            conversation(purpose="clarify", question_intent="fact", clarify_target="event"),
            "이미 확인된 대상을 다시 묻지 않는다",
        ),
        (
            "share-low-trust-only",
            SOCIAL_SKILL,
            {"candidate": None, "reason": "low_trust"},
            "보류에는 `candidate`를 `null`로 표시한다",
        ),
    ],
)
def test_gemini_sdk_mock_observes_body_only_after_selection(
    fixtures, low_trust_case, case_name, skill, output, body_marker
):
    case = low_trust_case if case_name == low_trust_case.name else fixtures[case_name]
    payloads = []
    turns = [
        ("load_capability", {"id": skill}),
        ("submit_judgment", output),
    ]

    async def respond(request):
        name, args = turns[len(payloads)]
        payloads.append(json.loads(await request.aread()))
        return httpx2.Response(
            200,
            json={
                "modelVersion": MODELS["gemini"],
                "candidates": [
                    {
                        "content": {
                            "role": "model",
                            "parts": [{"functionCall": {"name": name, "args": args}}],
                        },
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 500,
                    "candidatesTokenCount": 20,
                    "totalTokenCount": 520,
                },
            },
        )

    async def execute():
        meter = HttpMeter("gemini", TrialBudget(2))
        async with meter.client(httpx2.MockTransport(respond)) as client:
            result = await case.run(GameSkills(meter.model("mock", client)))
        return result, meter.report()

    result, report = asyncio.run(execute())
    assert result.loaded == skill and not result.failure
    assert result.acceptance == "full"
    assert report["http_calls"] == 2 and report["total_tokens"] == 1040
    first, second = (json.dumps(payload, ensure_ascii=False) for payload in payloads)
    assert SOCIAL_SKILL in first and INTERVIEW_SKILL in first
    assert body_marker not in first
    assert body_marker in second
    assert "request_npc_action" not in second
    declaration = next(
        declaration
        for tool in payloads[1]["tools"]
        for declaration in tool["functionDeclarations"]
        if declaration["name"] == "submit_judgment"
    )
    schema = declaration["parameters_json_schema"]
    assert set(schema["required"]) == (
        {"candidate"} if skill == SOCIAL_SKILL else {"purpose", "grounds"}
    )
    assert ("question_intent" in schema["properties"]) == (case_name == "free-question")
    if skill == SOCIAL_SKILL:
        assert {"type": "null"} in schema["properties"]["candidate"]["anyOf"]
        assert result.model_withhold


@pytest.fixture
def ending_host(fixtures, contracts):
    case = fixtures["final-reaction-before"]
    interview = case.context["interview"]
    state = NpcSession(case.principal.session_id, interview["caseVersion"], contracts=contracts)
    ending = deepcopy(case.event_or_ending)
    return case, interview, state, ending


def confirmed_verdict(ending):
    return {
        "verdictId": ending["verdictId"],
        "ending": ending["ending"],
        "caseSolved": ending["ending"] in {"true", "normal"},
        "reactionStatus": "pending",
        "claims": [],
    }


@pytest.mark.parametrize("kind", ENDING_FALLBACK)
@pytest.mark.parametrize(
    "output",
    [
        TimeoutError(),
        ModelHTTPError(503, "mock"),
        UsageLimitExceeded("mock budget"),
        ModelHTTPError(429, "mock"),
        {"text": "PRIVATE_CANARY"},
        conversation(999),
    ],
)
def test_ending_host_returns_safe_fallback(ending_host, kind, output):
    case, interview, state, ending = ending_host
    ending["ending"] = kind
    verdict = confirmed_verdict(ending)
    snapshot, original_verdict = state.snapshot(), deepcopy(verdict)
    skills, observed = scripted(output)
    result = asyncio.run(
        ending_reaction(skills, state, case.principal, ending, verdict=verdict, interview=interview)
    )
    assert result == {
        "verdictId": verdict["verdictId"],
        "npcId": case.principal.npc_id,
        "status": "fallback",
        "text": ENDING_FALLBACK[kind],
        "basisRefs": [],
    }
    assert len(observed) == 2
    assert state.snapshot() == snapshot and verdict == original_verdict


@pytest.mark.parametrize(
    "field",
    ["sessionId", "npcId", "caseVersion", "verdictId", "relationships", "visibleStatements"],
)
def test_ending_host_rejects_unapproved_context(ending_host, fixtures, field):
    case, interview, state, ending = ending_host
    verdict = confirmed_verdict(ending)
    if field == "visibleStatements":
        ending[field] = deepcopy(fixtures["final-reaction-published"].event_or_ending[field])
        ending[field][0]["text"] = "PRIVATE_CANARY"
    elif field == "relationships":
        ending[field][0]["trust"] = (ending[field][0]["trust"] + 1) % 100
    else:
        ending[field] = "different"
    skills, observed = scripted({})
    with pytest.raises(ContractError):
        asyncio.run(
            ending_reaction(
                skills, state, case.principal, ending, verdict=verdict, interview=interview
            )
        )
    assert not observed


def test_ending_host_uses_npc_voice_without_changing_the_verdict(ending_host, fixtures):
    case, interview, state, ending = ending_host
    verdict = confirmed_verdict(ending)
    lines = []
    other = fixtures["share-trust"]
    for npc in (case.principal.npc_id, other.principal.npc_id):
        speaker = NpcPrincipal(case.principal.session_id, npc)
        own_interview = deepcopy(interview)
        own_interview["npcId"] = own_interview["action"]["npcId"] = npc
        own_interview["previousTurns"] = []
        context = state.context(speaker, own_interview)
        own_ending = {
            **ending,
            "npcId": npc,
            "memoryRefs": [],
            "relationships": context["relationships"],
        }
        skills, observed = scripted(conversation(purpose="reflect"))
        result = asyncio.run(
            ending_reaction(
                skills, state, speaker, own_ending, verdict=verdict, interview=own_interview
            )
        )
        assert result["verdictId"] == verdict["verdictId"]
        assert result["status"] == "generated"
        assert observed[-1]["prompt"]["relationships"] == context["relationships"]
        lines.append(result["text"])
    assert lines[0] != lines[1]


def test_ending_host_renders_only_exact_approved_statement(ending_host, fixtures):
    case, interview, state, ending = ending_host
    [statement] = fixtures["final-reaction-published"].event_or_ending["visibleStatements"]
    ending["visibleStatements"] = [deepcopy(statement)]
    skills, _ = scripted(
        lambda prompt: conversation(
            len(prompt["sources"]), purpose="reflect", public_excerpt=len(prompt["sources"])
        )
    )
    result = asyncio.run(
        ending_reaction(
            skills,
            state,
            case.principal,
            ending,
            verdict=confirmed_verdict(ending),
            interview=interview,
            approved_statements=[statement],
        )
    )
    assert statement["text"] in result["text"]
    assert result["basisRefs"] == [{"type": "statement", "id": statement["statementId"]}]


def test_ending_host_context_timeout_returns_fallback(ending_host, monkeypatch):
    case, interview, state, ending = ending_host

    def unavailable(*args, **kwargs):
        raise TimeoutError("PRIVATE_CANARY")

    monkeypatch.setattr(state, "context", unavailable)
    skills, observed = scripted({})
    result = asyncio.run(
        ending_reaction(
            skills,
            state,
            case.principal,
            ending,
            verdict=confirmed_verdict(ending),
            interview=interview,
        )
    )
    assert result["status"] == "fallback"
    assert result["text"] == ENDING_FALLBACK[ending["ending"]]
    assert not observed


@pytest.fixture
def statement_example():
    return json.loads((CONTRACTS / "examples/official-statements.json").read_text(encoding="utf-8"))


def test_official_statement_contract(contracts, statement_example):
    example = statement_example
    for candidate in example["statementCandidates"]:
        contracts.validate("game", "StatementCandidate", candidate)
    with pytest.raises(ContractError):
        contracts.validate(
            "game", "StatementCandidate", {**example["statementCandidates"][0], "text": "old"}
        )
    for group, schema, example_key in [
        ("agent", "InterviewResponse", "interviewResponse"),
        ("game", "StatementRecord", "approvedRecord"),
        ("mcp", "NpcAction", "publish"),
        ("mcp", "NpcAction", "correct"),
    ]:
        record = example[example_key].copy()
        record.pop("utterance", None)
        contracts.validate(group, schema, record)
        for length in (1, 500):
            contracts.validate(group, schema, {**record, "utterance": "가" * length})
        for value in ("", " ", "가" * 501, None):
            with pytest.raises(ContractError):
                contracts.validate(group, schema, {**record, "utterance": value})
    reply = example["interviewResponse"]
    with pytest.raises(ContractError):
        contracts.validate("agent", "InterviewResponse", {**reply, "status": "fallback"})
    with pytest.raises(ContractError):
        contracts.validate(
            "agent",
            "InterviewResponse",
            {k: v for k, v in reply.items() if k != "statementCandidateId"},
        )


@pytest.mark.parametrize("placement", ["interview", "npc"])
@pytest.mark.parametrize("variant", ["safe", "missing", "extra-fact", "contradiction", "malformed"])
@pytest.mark.parametrize("case_name", ["evidence-e04", "free-question"])
def test_interview_proposes_statement_with_only_verified_expression(
    fixtures, statement_example, placement, variant, case_name
):
    case = fixtures[case_name]
    candidate = {
        **statement_example["statementCandidates"][0],
        "speakerNpcId": case.principal.npc_id,
    }
    context = deepcopy(case.context)
    target = context["interview"] if placement == "interview" else context
    target["statementCandidates"] = [candidate]
    safe = statement_example["publish"]["utterance"]
    lines = {
        "safe": safe,
        "extra-fact": safe + " PRIVATE_CANARY",
        "contradiction": "상자는 대기실에 두지 않았습니다.",
        "malformed": {"text": "PRIVATE_CANARY"},
    }
    choice = conversation(
        purpose="clarify" if placement == "interview" else "answer",
        statement_candidate=1,
        **({"statement_utterance": lines[variant]} if variant in lines else {}),
    )
    result, observed = run(replace(case, context=context), choice)
    assert len(observed) == 2
    assert result.value["status"] == "proposed"
    assert result.value["statementCandidateId"] == candidate["candidateId"]
    assert result.value.get("utterance") == (safe if variant == "safe" else None)
    assert result.value["basisRefs"] == candidate["basisRefs"]
    assert "statement_utterance" not in result.plan
    assert "PRIVATE_CANARY" not in str(result)


@pytest.mark.parametrize("variant", ["foreign", "duplicate", "conflict"])
def test_invalid_statement_projection_is_rejected_before_model(
    fixtures, statement_example, variant
):
    case = fixtures["evidence-e04"]
    context = deepcopy(case.context)
    candidate = {
        **statement_example["statementCandidates"][0],
        "speakerNpcId": case.principal.npc_id,
    }
    context["statementCandidates"] = [candidate]
    if variant == "foreign":
        candidate["speakerNpcId"] = "npc-elsewhere"
    elif variant == "duplicate":
        context["statementCandidates"].append({**candidate, "canonicalText": "다른 내용"})
    else:
        context["interview"]["statementCandidates"] = []
    skills, observed = scripted({})
    with pytest.raises(ContractError) as exc:
        asyncio.run(replace(case, context=context).run(skills))
    assert exc.value.code == ("FORBIDDEN" if variant == "foreign" else "INVALID_REQUEST")
    assert not observed


def test_interview_can_withhold_and_cannot_invent_a_candidate(fixtures, statement_example):
    case = fixtures["evidence-e04"]
    candidate = {
        **statement_example["statementCandidates"][0],
        "speakerNpcId": case.principal.npc_id,
    }
    choice = conversation(purpose="defer", statement_utterance="PRIVATE_CANARY")
    baseline, _ = run(case, choice)
    case = replace(case, context={**case.context, "statementCandidates": [candidate]})
    held, observed = run(case, choice)
    loaded_body = observed[-1]["loaded_body"]
    assert "공식 기록으로 남길 이유" in loaded_body
    assert "관련성이 부족하거나 공개 이유가 불분명하면 번호를 생략" in loaded_body
    assert held.value == baseline.value
    assert held.value["status"] == "proposed"
    assert "statementCandidateId" not in held.value and "PRIVATE_CANARY" not in str(held)
    invented, _ = run(case, conversation(purpose="answer", statement_candidate=2))
    assert invented.failure == "invalid_statement_candidate"
    assert invented.value["status"] == "fallback"
    assert "statementCandidateId" not in invented.value
