"""Directional relationship state for trusted, server-verified social effects."""

from collections.abc import Iterable, Mapping
from copy import copy
from dataclasses import dataclass, replace
from enum import Enum
from types import MappingProxyType
from typing import Literal

type RelationshipKey = tuple[str, str]
type RelationshipAxis = Literal["trust", "conflict", "protectiveness"]


@dataclass(frozen=True)
class RelationshipScores:
    trust: int
    conflict: int
    protectiveness: int

    def __post_init__(self) -> None:
        if any(
            type(score) is not int or not 0 <= score <= 100
            for score in (self.trust, self.conflict, self.protectiveness)
        ):
            raise ValueError("Relationship scores must be integers from 0 to 100.")


class RelationshipSignalKind(Enum):
    PROMISE_KEPT = "promise_kept"
    PROMISE_BROKEN = "promise_broken"
    REPEATED_PRESSURE = "repeated_pressure"
    OBSERVED_THREAT = "observed_threat"
    HELPFUL_SHARE = "helpful_share"


@dataclass(frozen=True)
class VerifiedRelationshipSignal:
    """Internal projection of an outcome already checked by the trusted host.

    The host supplies a stable occurrence ID for the underlying outcome, not the
    enclosing event or request ID. Promise outcomes use the same promise ID.
    """

    from_npc_id: str
    to_actor_id: str
    kind: RelationshipSignalKind
    occurrence_id: str


@dataclass(frozen=True)
class _RelationshipEffect:
    family: str
    axis: RelationshipAxis
    amount: int


RELATIONSHIP_POLICY_VERSION = 1

# Keep historical policy tables intact for replay. These values are for independent testing.
_POLICIES = MappingProxyType(
    {
        1: MappingProxyType(
            {
                RelationshipSignalKind.PROMISE_KEPT: _RelationshipEffect("promise", "trust", 8),
                RelationshipSignalKind.PROMISE_BROKEN: _RelationshipEffect("promise", "trust", -12),
                RelationshipSignalKind.REPEATED_PRESSURE: _RelationshipEffect(
                    "pressure", "conflict", 8
                ),
                RelationshipSignalKind.OBSERVED_THREAT: _RelationshipEffect(
                    "threat", "protectiveness", 8
                ),
                RelationshipSignalKind.HELPFUL_SHARE: _RelationshipEffect("share", "trust", 4),
            }
        )
    }
)


class RelationshipState:
    """One session's scores and consumed outcomes, staged before the host commits an event."""

    def __init__(
        self,
        initial: Mapping[RelationshipKey, RelationshipScores],
        *,
        policy_version: int = RELATIONSHIP_POLICY_VERSION,
    ) -> None:
        if type(policy_version) is not int or policy_version not in _POLICIES:
            raise ValueError("Unsupported relationship policy version.")
        self._policy_version = policy_version
        self._scores = dict(initial)
        for (source, target), scores in self._scores.items():
            if (
                not source
                or not target
                or source == target
                or not isinstance(scores, RelationshipScores)
            ):
                raise ValueError("A relationship requires distinct actors and valid scores.")
        self._consumed: dict[tuple[RelationshipKey, str, str], RelationshipSignalKind] = {}

    @property
    def policy_version(self) -> int:
        return self._policy_version

    def get(self, from_npc_id: str, to_actor_id: str) -> RelationshipScores | None:
        return self._scores.get((from_npc_id, to_actor_id))

    def for_npc(self, npc_id: str) -> dict[str, RelationshipScores]:
        return {
            target: scores for (source, target), scores in self._scores.items() if source == npc_id
        }

    def with_verified_signals(
        self, signals: Iterable[VerifiedRelationshipSignal]
    ) -> "RelationshipState":
        """Stage a validated batch and leave this state intact on any failure.

        Exact semantic repeats have no effect even across distinct game events.
        Host verification and publication with the event journal belong to the caller.
        """
        scores = self._scores.copy()
        consumed = self._consumed.copy()
        policy = _POLICIES[self._policy_version]
        for signal in signals:
            if not isinstance(signal, VerifiedRelationshipSignal):
                raise ValueError("A verified relationship signal is required.")
            pair = (signal.from_npc_id, signal.to_actor_id)
            if pair not in scores:
                raise ValueError("The relationship direction does not exist.")
            if not isinstance(signal.occurrence_id, str) or not signal.occurrence_id.strip():
                raise ValueError("A stable occurrence ID is required.")
            if not isinstance(signal.kind, RelationshipSignalKind):
                raise ValueError("Unsupported relationship signal kind.")

            effect = policy[signal.kind]
            key = (pair, effect.family, signal.occurrence_id)
            previous = consumed.get(key)
            if previous is signal.kind:
                continue
            if previous is not None:
                raise ValueError("Conflicting signals for the same relationship outcome.")

            current = scores[pair]
            updated = max(0, min(100, getattr(current, effect.axis) + effect.amount))
            scores[pair] = replace(current, **{effect.axis: updated})
            consumed[key] = signal.kind

        staged = copy(self)
        staged._scores = scores
        staged._consumed = consumed
        return staged
