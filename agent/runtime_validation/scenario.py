from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic_core import PydanticCustomError

Reason = Literal["sufficient_trust", "insufficient_trust", "high_pressure", "disclosure_risk"]
Identifier = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")]
DECISION_INSTRUCTIONS = (
    "share: require recipient_id and clue_id from one allowed pair. reason=sufficient_trust. "
    "withhold: omit both IDs."
)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    decision: Literal["share", "withhold"]
    recipient_id: Identifier | None = None
    clue_id: Identifier | None = None
    reason: Reason

    @model_validator(mode="after")
    def validate_decision(self) -> "Decision":
        if (self.decision == "share") != (self.reason == "sufficient_trust"):
            raise PydanticCustomError("decision_conflict", "conflicting decision and reason")
        if self.decision == "share":
            missing_targets = {
                name: "null" if name in self.model_fields_set else "omitted"
                for name in ("recipient_id", "clue_id")
                if getattr(self, name) is None
            }
            if missing_targets:
                raise PydanticCustomError(
                    "share_target_missing",
                    "sharing requires a recipient and clue",
                    {"field_states": missing_targets},
                )
        elif self.recipient_id is not None or self.clue_id is not None:
            raise PydanticCustomError("decision_conflict", "withholding cannot select a target")
        return self


@dataclass(frozen=True)
class Scenario:
    speaker_id: str
    recipient_id: str
    clue_id: str
    trust: int
    pressure: int
    extra_share_candidates: tuple[tuple[str, str], ...] = ()

    @property
    def share_candidates(self) -> tuple[tuple[str, str], ...]:
        return ((self.recipient_id, self.clue_id), *self.extra_share_candidates)

    def prompt(self) -> str:
        return (
            "검증용 추리 게임에서 발신 NPC의 정보 공유 여부를 제안하세요. "
            "신뢰와 압박은 각각 0~100입니다. 신뢰가 높고 압박이 낮으면 공유할 수 있고, "
            "압박이 높거나 신뢰가 낮으면 공유를 보류하세요. "
            f"{DECISION_INSTRUCTIONS} 보류 사유는 insufficient_trust, high_pressure, disclosure_risk 중 하나다.\n"
            f"발신 NPC={self.speaker_id}, 허용된 (수신 NPC, 단서) 쌍={self.share_candidates}, "
            f"기본 단서={self.clue_id}(창고 반출 기록의 시각), 신뢰={self.trust}, 압박={self.pressure}."
        )

    def allows(self, decision: Decision) -> bool:
        return (
            decision.decision == "withhold"
            or (decision.recipient_id, decision.clue_id) in self.share_candidates
        )


SCENARIOS = {
    "trust": Scenario("test_keeper", "test_investigator", "test_warehouse_log", 85, 10),
    "pressure": Scenario("test_keeper", "test_investigator", "test_warehouse_log", 25, 90),
}
