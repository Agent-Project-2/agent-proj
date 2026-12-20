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
    additional_expression_fields: ClassVar[frozenset[str]] = frozenset()
    _invalid_expressions: frozenset[str] = PrivateAttr(default_factory=frozenset)

    @model_validator(mode="wrap")
    @classmethod
    def validate_expression(cls, value: object, handler: ModelWrapValidatorHandler[Self]) -> Self:
        try:
            return handler(value)
        except ValidationError as exc:
            optional = {cls.expression_field} | cls.additional_expression_fields
            errors = [error["loc"] for error in exc.errors(include_input=False)]
            if not isinstance(value, dict) or any(
                not loc or loc[0] not in optional for loc in errors
            ):
                raise
            invalid = frozenset(loc[0] for loc in errors)
            choice = handler({key: item for key, item in value.items() if key not in invalid})
            choice._invalid_expressions = invalid
            return choice

    @property
    def expression_issue(self) -> str | None:
        if "expression_plan" in self._invalid_expressions:
            return "invalid_expression_plan"
        return f"invalid_{self.expression_field}" if self._invalid_expressions else None


class ExpressionPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    material: str = Field(min_length=1, max_length=40)
    focus: Literal["meaning", "verification", "exchange"]


class ConversationChoice(ChoiceWithExpression):
    expression_field = "certainty"
    additional_expression_fields = frozenset({"expression_plan"})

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
    expression_plan: ExpressionPlan | None = None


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


class FreeQuestionChoice(InterviewChoice):
    additional_expression_fields = ConversationChoice.additional_expression_fields | {
        "question_intent",
        "clarify_target",
    }

    question_intent: Literal["fact", "follow_up", "exchange"] | None = None
    clarify_target: Literal["person", "event", "time", "record"] | None = None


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
        if (
            expression_issue is None
            and choice.certainty == "supported"
            and not any(
                ground.relation != "context"
                and source.kind not in {"transmitted", "inference"}
                and (
                    source.direct
                    or source.kind
                    in {"official_record", "presented_evidence", "previously_presented_evidence"}
                )
                for ground, source in zip(choice.grounds, grounds, strict=True)
            )
        ):
            expression_issue = "unsupported_certainty"
        return grounds, claim, next_check, expression_issue


@dataclass(frozen=True)
class ExpressionMaterial:
    focus: str
    source: Source | None = None
    action: str | None = None


# Refer to the shared moment without repeating the player's words or naming the game action.
EXCHANGES = {
    "question": "그 질문",
    "persuade": "그 말씀",
    "present_evidence": "보여 주신 자료",
}


@dataclass(frozen=True)
class ConversationVoice:
    reflection: str
    verification: str
    response: str


# Reusable predicates, keyed by established traits. Subjects come from validated materials.
VOICES = {
    "다정하고 눈치가 빠름": ConversationVoice(
        "좀 더 곱씹어 볼게요.", "하나씩 맞춰 보죠.", "그냥 넘기긴 어렵네요."
    ),
    "분석적": ConversationVoice(
        "어디까지 믿을 수 있을지 생각해 봐야겠네요.",
        "확인할 수 있는 데부터 보죠.",
        "생각해 볼 만하네요.",
    ),
    "사교적이고 대담함": ConversationVoice(
        "자꾸 마음에 걸리네요.", "어디가 눈에 띄는지 같이 볼래요?", "저도 듣고 있어요."
    ),
    "침착하고 정중함": ConversationVoice(
        "생각이 조금 더 필요할 것 같아요.",
        "서두르지 말고 같이 살펴볼까요?",
        "저도 마음에 두고 있어요.",
    ),
}
DEFAULT_VOICE = ConversationVoice("조금 더 생각해 볼게요.", "다시 살펴보죠.", "잘 들었어요.")

CLARIFICATION_TARGETS = {
    "person": "어느 분을",
    "event": "어떤 일을",
    "time": "어느 시점을",
    "record": "어떤 기록을",
}

QUESTION_TONE = {
    "다정하고 눈치가 빠름": ("말씀하시는지 좀 짚어 주실래요?", "그건 지금 말씀드리기 어렵네요."),
    "분석적": ("말씀하시는지 먼저 정확히 짚어 주시겠어요?", "그 부분은 지금 답하기 어렵습니다."),
    "사교적이고 대담함": (
        "말씀하시는 거예요? 거기부터 얘기해 봐요.",
        "그 얘기는 지금 하기 어려워요.",
    ),
    "침착하고 정중함": ("말씀하시는지 여쭤봐도 될까요?", "그 부분은 지금 말씀드리기 어렵습니다."),
}


def question_reply(
    choice: FreeQuestionChoice,
    view: DecisionContext,
    grounds: list[Source],
    next_check: Source | None,
    previous_turns: list[Record],
    materials: dict[str, ExpressionMaterial],
) -> tuple[InterviewChoice, Source | None, str | None]:
    """Check whether a factual reply can deliver the selected answer or next step."""
    plan = choice.expression_plan
    public_grounds = [source for source in grounds if source.public_ref and source.public_label]
    if choice.question_intent == "exchange" or (
        choice.question_intent is None
        and (
            choice.purpose != "answer"
            or not (public_grounds or (plan is not None and plan.focus == "exchange"))
        )
    ):
        return choice, next_check, None

    ask, defer = next(
        (QUESTION_TONE[trait] for trait in view.profile["traits"] if trait in QUESTION_TONE),
        ("말씀하시는지 알려 주시겠어요?", "그 부분은 지금 답하기 어렵습니다."),
    )
    if choice.purpose == "clarify" and choice.clarify_target is not None:
        target = CLARIFICATION_TARGETS[choice.clarify_target]
        line = f"{target} {ask}"
        if not any(turn["text"] == line for turn in previous_turns):
            return choice, None, line

    if choice.public_excerpt is not None and choice.purpose in {"answer", "reflect", "reconsider"}:
        source = view.get_source(choice.public_excerpt)
        if source in grounds and source.public_ref is not None and source.public_excerpt:
            return choice.model_copy(update={"expression_plan": None}), next_check, None

    # A source chosen for a factual reply must also be among its validated grounds.
    material = _planned_material(choice, materials)
    if plan is not None and material is not None and material.source is not None:
        number = next(
            (
                ground.source
                for ground in choice.grounds
                if plan.material == f"source-{ground.source}"
            ),
            None,
        )
        source = material.source
        if (
            number is not None
            and view.get_source(number) is source
            and source.public_ref is not None
        ):
            if source.public_excerpt and choice.purpose in {"answer", "reflect", "reconsider"}:
                return (
                    choice.model_copy(update={"expression_plan": None, "public_excerpt": number}),
                    next_check,
                    None,
                )
            if material.focus == "verification" and source.public_label:
                next_check = source

    # A grounding reference alone does not authorize quoting the whole record.
    if (
        choice.purpose == "answer"
        and plan is None
        and choice.expression_issue is None
        and choice.public_excerpt is None
        and next_check is None
        and len(public_grounds) == 1
    ):
        next_check = public_grounds[0]

    if next_check is not None and next_check.public_ref is not None and next_check.public_label:
        if choice.purpose == "defer":
            label = _check_label(next_check)
            return choice, next_check, f"{defer} ‘{label}’부터 확인해 보시겠어요?"
        if choice.purpose in {"answer", "clarify", "cross_check", "reflect"}:
            return (
                choice.model_copy(
                    update={
                        "purpose": "cross_check",
                        "expression_plan": None,
                        "public_excerpt": None,
                    }
                ),
                next_check,
                None,
            )

    return choice.model_copy(update={"purpose": "defer"}), None, defer


def expression_materials(view: DecisionContext, actions: set[str]) -> dict[str, ExpressionMaterial]:
    materials = {}
    for number, source in enumerate(view.sources, 1):
        if source.public_ref is None or not view.relevant(source):
            continue
        if source.kind == "visible_statement" and source.public_excerpt:
            materials[f"source-{number}"] = ExpressionMaterial("meaning", source=source)
        elif (
            source.kind in {"presented_evidence", "previously_presented_evidence"}
            and source.public_label
        ):
            materials[f"source-{number}"] = ExpressionMaterial("verification", source=source)
    for action in EXCHANGES:
        if action in actions:
            materials[f"action-{action}"] = ExpressionMaterial("exchange", action=action)
    return materials


def _planned_material(
    choice: ConversationChoice, materials: dict[str, ExpressionMaterial]
) -> ExpressionMaterial | None:
    plan = choice.expression_plan
    if plan is None:
        return None
    material = materials.get(plan.material)
    purposes = {
        "meaning": {"answer", "reflect", "reconsider"},
        "verification": {"answer", "cross_check", "reflect"},
        "exchange": {"answer", "reflect"},
    }
    if (
        material is None
        or plan.focus != material.focus
        or choice.purpose not in purposes[plan.focus]
        or choice.public_excerpt is not None
    ):
        return None
    return material


def render_expression(
    choice: ConversationChoice,
    view: DecisionContext,
    materials: dict[str, ExpressionMaterial],
    *,
    final_reaction: bool = False,
) -> tuple[str, Source | None] | None:
    material = _planned_material(choice, materials)
    if material is None:
        return None
    voice = next(
        (VOICES[trait] for trait in view.profile["traits"] if trait in VOICES), DEFAULT_VOICE
    )
    source = material.source
    if material.focus == "meaning" and source is not None:
        if source.source_actor == view.profile["npcId"]:
            subject = "제가 했던 말"
        else:
            subject = f"{source.public_label} 씨 말" if source.public_label else "기록에 남은 그 말"
        return f"{subject}, {voice.reflection}", source
    if material.focus == "verification" and source is not None:
        return f"‘{source.public_label}’이요? {voice.verification}", source
    if material.action is not None:
        subject = EXCHANGES[material.action]
        if final_reaction and material.action != "present_evidence":
            subject = "그때 하신 질문" if material.action == "question" else "나눴던 얘기"
        return f"{subject}요. {voice.response}", None
    return None


def _check_label(source: Source | None) -> str | None:
    label = source.public_label if source else None
    if label and source.kind == "visible_statement":
        return f"{label} 씨의 공식 진술"
    return label


def render_conversation(
    choice: ConversationChoice,
    view: DecisionContext,
    next_check: Source | None,
    *,
    final_reaction: bool = False,
) -> str:
    # Only host-authorized text or labels are copied. Model output contains selectors.
    label = _check_label(next_check)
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
