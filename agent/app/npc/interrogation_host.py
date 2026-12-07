"""Connect an interview to the existing game contract and authenticated NPC state."""

from collections.abc import Sequence

from .contracts import ContractError, Contracts, NpcPrincipal, Record
from .interrogation import (
    Judge,
    JudgmentContext,
    ObservedAction,
    ReplyOption,
    ShareOption,
    SourceRef,
    analyze_action,
    select_reply,
)
from .state import NpcSession
from .statements import scoped_statements, verified_utterance

SAFE_UTTERANCE = "지금은 답하기 어렵습니다. 확보한 자료는 수첩에서 다시 확인할 수 있습니다."


def respond_to_interview(
    session: NpcSession,
    principal: NpcPrincipal,
    interview: Record,
    *,
    judge: Judge,
    replies: Sequence[ReplyOption],
    public_basis_refs: Sequence[SourceRef] = (),
    observations: Sequence[ObservedAction] = (),
    allowed_memory_ids: frozenset[str] = frozenset(),
    allowed_belief_ids: frozenset[str] = frozenset(),
    relationships: Sequence[Record] = (),
    share_candidates: Sequence[Record] = (),
    pressure: int = 0,
    disclosure_risk: int = 0,
    contracts: Contracts | None = None,
) -> Record:
    """Return a proposal from a trusted host's projections, with no state writes.

    The game host authenticates the actor and verifies evidence ownership, location
    and exact disclosure fragments before calling. The actor or judge cannot supply
    the grants. NPC-readable memories and player-visible utterances have separate grants.
    Optional relationship rows assert values already held by the session. The judge
    receives the full outgoing projection from the same authenticated context read.
    """
    contracts = contracts or Contracts()
    npc_context = session.context(
        principal,
        interview,
        relationships=relationships,
        share_candidates=share_candidates,
        pressure=pressure,
        disclosure_risk=disclosure_risk,
    )
    interview = npc_context["interview"]
    try:
        signals = analyze_action(interview, observations)
    except ValueError as exc:
        raise ContractError("FORBIDDEN", "현재 면담에서 허용된 관찰만 사용할 수 있습니다.") from exc

    public_refs = tuple(public_basis_refs)
    for ref in public_refs:
        contracts.validate("core", "SourceRef", ref.record())
        if ref.kind not in {"evidence", "statement"}:
            raise ContractError("FORBIDDEN", "공개 가능한 증거와 진술만 인용할 수 있습니다.")
    scoped_replies = tuple(
        reply for reply in replies if all(ref in public_refs for ref in reply.basis_refs)
    )
    if len({reply.id for reply in scoped_replies}) != len(scoped_replies):
        raise ContractError("INVALID_REQUEST", "면담 응답 후보의 ID가 중복되었습니다.")
    statements = {
        key: row
        for key, row in scoped_statements(principal.npc_id, interview, npc_context).items()
        if all(SourceRef(ref["type"], ref["id"]) in public_refs for ref in row["basisRefs"])
    }
    context = JudgmentContext(
        interview={key: value for key, value in interview.items() if key != "statementCandidates"},
        statement_candidates=tuple(statements.values()),
        signals=signals,
        profile=npc_context["profile"],
        memories=tuple(
            row for row in npc_context["memories"] if row["memoryId"] in allowed_memory_ids
        ),
        beliefs=tuple(
            row for row in npc_context["beliefs"] if row["beliefId"] in allowed_belief_ids
        ),
        relationships=tuple(npc_context["relationships"]),
        pressure=npc_context["pressure"],
        disclosure_risk=npc_context["disclosureRisk"],
        public_basis_refs=public_refs,
        replies=scoped_replies,
        share_options=tuple(
            ShareOption(
                row["recipientNpcId"],
                row["fragmentId"],
                SourceRef(row["sourceRef"]["type"], row["sourceRef"]["id"]),
            )
            for row in npc_context["shareCandidates"]
        ),
    )
    response = {
        "sessionId": principal.session_id,
        "requestId": interview["requestId"],
        "npcId": principal.npc_id,
    }
    selected = select_reply(context, judge)
    if selected is not None:
        reply, judgment = selected
        decision = {"decision": "withhold", "reason": judgment.withhold_reason}
        if judgment.share is not None:
            decision = {
                "decision": "share",
                "reason": "sufficient_trust",
                "candidate": judgment.share.record(),
            }
        proposed = {
            **response,
            "status": "proposed",
            "utterance": reply.utterance,
            "basisRefs": [ref.record() for ref in reply.basis_refs],
            "decision": decision,
        }
        candidate_id = judgment.statement_candidate_id
        if candidate_id is not None:
            candidate = statements.get(candidate_id) if type(candidate_id) is str else None
            if candidate is None or reply.mode != "answer":
                proposed = None
            else:
                proposed["statementCandidateId"] = candidate_id
                proposed["basisRefs"] = candidate["basisRefs"]
                line = verified_utterance(candidate, proposed.pop("utterance"))
                if line is not None:
                    proposed["utterance"] = line
        try:
            contracts.validate("agent", "InterviewResponse", proposed)
        except ContractError:
            pass
        else:
            return proposed

    fallback = {
        **response,
        "status": "fallback",
        "utterance": SAFE_UTTERANCE,
        "basisRefs": [],
        "decision": {"decision": "withhold", "reason": "unavailable"},
    }
    contracts.validate("agent", "InterviewResponse", fallback)
    return fallback
