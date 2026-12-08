"""Skill-local projections and judgments over host-authorized data."""

from dataclasses import dataclass, field
from typing import Annotated, ClassVar, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    ModelWrapValidatorHandler,
    PrivateAttr,
    ValidationError,
    model_validator,
)

from agent.app.npc.contracts import Record

MAX_MEMORIES = 12
MAX_PUBLIC_EXCERPT = 600


class RejectedJudgmentError(Exception):
    """Controlled failure whose code contains no model input or output."""


class Ground(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    source: int = Field(ge=1, description="Number from sources.")
    relation: Literal["supports", "contradicts", "limits", "context"]


class ChoiceWithExpression(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    expression_field: ClassVar[str]
    _invalid_expression: bool = PrivateAttr(default=False)

    @model_validator(mode="wrap")
    @classmethod
    def validate_expression(cls, value: object, handler: ModelWrapValidatorHandler[Self]) -> Self:
        try:
            return handler(value)
        except ValidationError as exc:
            if not isinstance(value, dict) or any(
                error["loc"] != (cls.expression_field,) for error in exc.errors(include_input=False)
            ):
                raise
            without_expression = {
                key: item for key, item in value.items() if key != cls.expression_field
            }
            choice = handler(without_expression)
            choice._invalid_expression = True
            return choice

    @property
    def expression_issue(self) -> str | None:
        return f"invalid_{self.expression_field}" if self._invalid_expression else None


class ConversationChoice(ChoiceWithExpression):
    expression_field = "certainty"

    purpose: Literal["answer", "clarify", "cross_check", "defer", "reflect", "reconsider"]
    grounds: list[Ground] = Field(max_length=4)
    claim: int | None = Field(
        default=None,
        ge=1,
        description="Source of the claim under review, if one is cited.",
    )
    next_check: int | None = Field(default=None, ge=1, description="Known source to consult next.")
    public_excerpt: int | None = Field(
        default=None, ge=1, description="Ground with a public excerpt to quote."
    )
    certainty: Literal["unknown", "tentative", "supported"] | None = None


def _optional_statement_line(value: object) -> str | None:
    if type(value) is str and 1 <= len(value) <= 500 and value.strip():
        return value
    return None


StatementLine = Annotated[str | None, BeforeValidator(_optional_statement_line)]


class InterviewChoice(ConversationChoice):
    statement_candidate: int | None = Field(
        default=None, ge=1, description="Number from statement_candidates, if publishing."
    )
    statement_utterance: StatementLine = None


class SocialChoice(ChoiceWithExpression):
    expression_field = "reason"

    candidate: int | None = Field(ge=1, description="Number from candidates, or null to withhold.")
    grounds: list[Ground] = Field(default_factory=list, max_length=4)
    statement_utterance: StatementLine = None
    reason: (
        Literal[
            "sufficient_trust",
            "goal_alignment",
            "low_trust",
            "pressure",
            "disclosure_risk",
            "uncertain_source",
            "goal_conflict",
        ]
        | None
    ) = None


@dataclass(frozen=True)
class Source:
    kind: str
    summary: str
    ref: Record
    origin: Record | None = None
    source_actor: str | None = None
    game_minute: int | None = None
    received_event: str | None = None
    direct: bool = False
    belief_basis: tuple[int, ...] = ()
    public_ref: Record | None = None
    public_label: str | None = None
    public_text: str | None = None

    @property
    def public_excerpt(self) -> str | None:
        if self.public_text and len(self.public_text) <= MAX_PUBLIC_EXCERPT:
            return self.public_text
        return None


@dataclass
class DecisionContext:
    profile: Record
    relationships: list[Record]
    pressure: int
    sources: list[Source] = field(default_factory=list)
    focus_refs: tuple[Record, ...] | None = None

    def relevant(self, source: Source) -> bool:
        if self.focus_refs is None:
            return True
        return (
            source.ref in self.focus_refs
            or source.origin in self.focus_refs
            or any(self.relevant(self.sources[number - 1]) for number in source.belief_basis)
        )

    def add_memories(self, rows: list[Record], beliefs: list[Record] | None = None) -> None:
        memories = [
            Source(
                row["kind"],
                row["summary"],
                {"type": "memory", "id": row["memoryId"]},
                origin=row["originSourceRef"],
                source_actor=row["sourceActorId"],
                game_minute=row["gameMinute"],
                received_event=row["receivedEventId"],
                direct=row["direct"],
                public_text=row["summary"] if row["visibility"]["kind"] == "public" else None,
            )
            for row in rows
        ]
        if self.focus_refs is not None:
            # Keep relevant older memories ahead of unrelated ones in the input budget.
            memories.sort(key=self.relevant)
        self.sources.extend(memories[-MAX_MEMORIES:])
        for belief in beliefs or ():
            if belief["status"] == "withheld" or not belief["basisRefs"]:
                continue
            basis = []
            for ref in belief["basisRefs"]:
                number = next(
                    (
                        i
                        for i, source in enumerate(self.sources, 1)
                        if source.ref == ref or source.origin == ref
                    ),
                    None,
                )
                if number is None:
                    break
                basis.append(number)
            else:
                self.sources.append(
                    Source(
                        belief["status"] + "_belief",
                        belief["summary"],
                        {"type": "belief", "id": belief["beliefId"]},
                        belief_basis=tuple(basis),
                    )
                )

    def project(self) -> Record:
        origins: dict[tuple[str, str], int] = {}
        sources = []
        for number, source in enumerate(self.sources, 1):
            row = {"number": number, "kind": source.kind, "summary": source.summary}
            if source.origin:
                kind, ref_id = source.origin["type"], source.origin["id"]
                row["origin"] = {
                    "type": kind,
                    "group": origins.setdefault((kind, ref_id), number),
                }
                if kind in {"evidence", "statement"}:
                    row["origin"]["id"] = ref_id
            if source.source_actor is not None:
                row["sourceActorId"] = source.source_actor
                row["direct"] = source.direct
                row["gameMinute"] = source.game_minute
                if source.kind == "transmitted" and source.received_event:
                    row["receivedGameMinute"] = source.game_minute
            if source.belief_basis:
                row["basisNumbers"] = source.belief_basis
            if source.public_excerpt is not None:
                row["publicExcerptAvailable"] = True
            if self.focus_refs is not None:
                row["relatedToQuestion"] = self.relevant(source)
            sources.append(row)
        return {
            "traits": self.profile["traits"],
            "goals": self.profile["goals"],
            "relationships": self.relationships,
            "pressure": self.pressure,
            "questionScopeKnown": self.focus_refs is not None,
            "sources": sources,
        }

    def get_source(self, number: int) -> Source:
        if number > len(self.sources):
            raise RejectedJudgmentError("unknown_source_number")
        source = self.sources[number - 1]
        if not self.relevant(source):
            raise RejectedJudgmentError("unrelated_source")
        return source

    def ground_sources(self, grounds: list[Ground]) -> list[Source]:
        numbers = [ground.source for ground in grounds]
        if len(set(numbers)) != len(numbers):
            raise RejectedJudgmentError("duplicate_ground")
        return [self.get_source(number) for number in numbers]

    def basis_refs(self, grounds: list[Source]) -> list[Record]:
        refs: list[Record] = []
        for ground in grounds:
            basis = [self.sources[number - 1].ref for number in ground.belief_basis]
            for ref in basis or [ground.ref]:
                if ref not in refs:
                    refs.append(ref)
        return refs

    def resolve_conversation(
        self, choice: ConversationChoice
    ) -> tuple[list[Source], Source | None, Source | None, str | None]:
        grounds = self.ground_sources(choice.grounds)
        claim = self.get_source(choice.claim) if choice.claim is not None else None
        next_check = self.get_source(choice.next_check) if choice.next_check is not None else None
        if choice.purpose == "reconsider" and not any(
            source.kind == "revised_belief" for source in grounds
        ):
            raise RejectedJudgmentError("inconsistent_belief")
        expression_issue = choice.expression_issue
        if choice.certainty == "supported" and not any(
            ground.relation != "context"
            and source.kind not in {"transmitted", "inference"}
            and (source.direct or source.kind in {"official_record", "presented_evidence"})
            for ground, source in zip(choice.grounds, grounds, strict=True)
        ):
            expression_issue = "unsupported_certainty"
        return grounds, claim, next_check, expression_issue


def render_conversation(
    choice: ConversationChoice,
    view: DecisionContext,
    next_check: Source | None,
    *,
    final_reaction: bool = False,
) -> str:
    # Only host-authorized text or labels are copied. Model output contains selectors.
    label = next_check.public_label if next_check else None
    lines = {
        "answer": "제가 확인한 범위에서 답하겠습니다.",
        "clarify": "어떤 기록을 말씀하시는지 조금 더 알려 주시겠어요?",
        "cross_check": f"‘{label}’부터 다시 대조해 보겠습니다."
        if label
        else "처음 나온 기록이나 직접 본 사람부터 확인하겠습니다.",
        "defer": "그 이야기에는 지금 답하기 어렵습니다.",
        "reflect": "오늘 확인한 일을 더 생각해 보겠습니다.",
        "reconsider": "제가 가지고 있던 생각을 다시 살펴보게 됐습니다.",
    }
    if final_reaction:
        voices = {
            "다정하고 눈치가 빠름": "여기까지 오느라 애쓰셨어요.",
            "분석적": "확인한 것부터 차분히 정리하겠습니다.",
            "사교적이고 대담함": "이렇게 마무리되는군요. 생각할 거리가 생겼어요.",
            "침착하고 정중함": "오늘 들은 이야기는 오래 기억하겠습니다.",
        }
        voice = next((voices[trait] for trait in view.profile["traits"] if trait in voices), None)
        lines.update(
            answer=voice or "오늘 확인한 일은 기억하겠습니다.",
            clarify="아직 이해하지 못한 부분이 남아 있습니다.",
            defer="지금은 여기까지만 이야기하겠습니다.",
            cross_check="기록은 다시 살펴보겠습니다.",
        )
        if voice:
            lines["reflect"] = f"{voice} 오늘 일을 좀 더 생각해 보겠습니다."
    line = lines[choice.purpose]
    if choice.public_excerpt is None:
        return line
    source = view.get_source(choice.public_excerpt)
    if source.public_excerpt is None:
        raise RejectedJudgmentError("excerpt_outside_public_scope")
    if choice.purpose not in {"answer", "reflect", "reconsider"} or choice.public_excerpt not in {
        ground.source for ground in choice.grounds
    }:
        raise RejectedJudgmentError("excerpt_without_disclosure_intent")
    return f"{line}\n“{source.public_excerpt}”"


def public_refs(sources: list[Source]) -> list[Record]:
    refs = []
    for source in sources:
        ref = source.public_ref
        if ref is not None and ref not in refs:
            refs.append(ref)
    return refs
