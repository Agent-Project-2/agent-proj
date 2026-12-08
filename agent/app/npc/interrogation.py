"""Model-independent interview input and response selection."""

from collections.abc import Callable, Sequence
from copy import deepcopy
from dataclasses import dataclass, replace
from typing import Any, Literal

type Record = dict[str, Any]
type ReplyMode = Literal["answer", "clarify", "withhold"]
type ObservationKind = Literal[
    "promise_kept",
    "promise_broken",
    "scope_respected",
    "unauthorized_disclosure",
    "threat",
    "investigation",
]


@dataclass(frozen=True)
class SourceRef:
    kind: str
    id: str

    def record(self) -> dict[str, str]:
        return {"type": self.kind, "id": self.id}


@dataclass(frozen=True)
class ObservedAction:
    """Host-certified observation. A promise result must identify the original promise."""

    session_id: str
    npc_id: str
    event_id: str
    kind: ObservationKind
    promise_event_id: str | None = None


@dataclass(frozen=True)
class ActionSignals:
    action_type: str
    question: str | None
    presented_evidence_id: str | None
    previous_evidence_ids: tuple[str, ...]
    observations: tuple[ObservedAction, ...]
    trust_support_events: tuple[str, ...]
    trust_loss_events: tuple[str, ...]
    pressure_events: tuple[str, ...]


def analyze_action(interview: Record, observations: Sequence[ObservedAction] = ()) -> ActionSignals:
    """Extract observed facts. The judge interprets phrasing, repetition, and pressure."""
    action = interview["action"]
    previous_turns = interview["previousTurns"]
    scoped: dict[str, ObservedAction] = {}
    for observation in observations:
        if (observation.session_id, observation.npc_id) != (
            interview["sessionId"],
            interview["npcId"],
        ):
            raise ValueError("The observation belongs to a different interview scope.")
        if observation.kind in {"promise_kept", "promise_broken"} and (
            not observation.promise_event_id or observation.promise_event_id == observation.event_id
        ):
            raise ValueError("A promise result requires the original promise event.")
        if scoped.setdefault(observation.event_id, observation) != observation:
            raise ValueError("The same observation event has conflicting content.")

    return ActionSignals(
        action_type=action["type"],
        question=action.get("text"),
        presented_evidence_id=action.get("evidenceId"),
        previous_evidence_ids=tuple(
            dict.fromkeys(
                turn["presentedEvidenceId"]
                for turn in previous_turns
                if turn["presentedEvidenceId"] is not None
            )
        ),
        observations=tuple(scoped.values()),
        trust_support_events=tuple(
            row.event_id
            for row in scoped.values()
            if row.kind in {"promise_kept", "scope_respected"}
        ),
        trust_loss_events=tuple(
            row.event_id
            for row in scoped.values()
            if row.kind in {"promise_broken", "unauthorized_disclosure", "threat"}
        ),
        pressure_events=tuple(
            row.event_id
            for row in scoped.values()
            if row.kind in {"unauthorized_disclosure", "threat"}
        ),
    )


@dataclass(frozen=True)
class ReplyOption:
    """A host-authorized utterance and its public basis for this specific interview."""

    id: str
    mode: ReplyMode
    utterance: str
    basis_refs: tuple[SourceRef, ...] = ()


@dataclass(frozen=True)
class ShareOption:
    recipient_npc_id: str
    fragment_id: str
    source_ref: SourceRef

    def record(self) -> Record:
        return {
            "recipientNpcId": self.recipient_npc_id,
            "fragmentId": self.fragment_id,
            "sourceRef": self.source_ref.record(),
        }


@dataclass(frozen=True)
class JudgmentContext:
    interview: Record
    signals: ActionSignals
    profile: Record
    memories: tuple[Record, ...]
    beliefs: tuple[Record, ...]
    relationships: tuple[Record, ...]
    pressure: int
    disclosure_risk: int
    public_basis_refs: tuple[SourceRef, ...]
    replies: tuple[ReplyOption, ...]
    share_options: tuple[ShareOption, ...]
    statement_candidates: tuple[Record, ...] = ()

    def relationship_to(self, target_actor_id: str) -> Record | None:
        """Read the interview NPC's outgoing relationship from this context snapshot."""
        npc_id = self.interview["npcId"]
        return next(
            (
                row
                for row in self.relationships
                if row["fromNpcId"] == npc_id and row["toActorId"] == target_actor_id
            ),
            None,
        )


@dataclass(frozen=True)
class Judgment:
    """Local selection interface. A runtime adapter can translate its own output to it."""

    reply_id: str
    share: ShareOption | None = None
    withhold_reason: str = "no_candidate"
    statement_candidate_id: str | None = None


type Judge = Callable[[JudgmentContext], object]


def select_reply(context: JudgmentContext, judge: Judge) -> tuple[ReplyOption, Judgment] | None:
    """Run an injected judge and resolve its selection against the original grants."""
    judge_context = deepcopy(context)
    try:
        judgment = judge(judge_context)
    except Exception:
        # An external judge can fail without supplying a result.
        return None
    if type(judgment) is not Judgment or type(judgment.reply_id) is not str:
        return None
    reply = next((row for row in context.replies if row.id == judgment.reply_id), None)
    if reply is None or any(ref not in context.public_basis_refs for ref in reply.basis_refs):
        return None
    requested = judgment.share
    if requested is not None:
        if type(requested) is not ShareOption or type(requested.source_ref) is not SourceRef:
            return None
        fields = (
            requested.recipient_npc_id,
            requested.fragment_id,
            requested.source_ref.kind,
            requested.source_ref.id,
        )
        if any(type(field) is not str for field in fields):
            return None
        approved = next((grant for grant in context.share_options if grant == requested), None)
        if approved is None:
            return None
        judgment = replace(judgment, share=approved)
    return reply, judgment
