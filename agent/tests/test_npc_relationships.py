from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
from itertools import permutations

import pytest

from agent.app.npc.case_01_relationships import CASE_01_RELATIONSHIPS_V1
from agent.app.npc.relationships import (
    RELATIONSHIP_POLICY_VERSION,
    RelationshipScores,
    RelationshipSignalKind,
    RelationshipState,
    VerifiedRelationshipSignal,
)

NPCS = ("taeseok", "seonwoo", "yeojin", "haewon")
NEUTRAL = RelationshipScores(50, 0, 0)


@pytest.fixture
def state():
    return RelationshipState(CASE_01_RELATIONSHIPS_V1)


def signal(kind, occurrence, *, source="npc-a", target="npc-b"):
    return VerifiedRelationshipSignal(source, target, kind, occurrence)


def test_case_01_defines_all_16_relationship_directions(state):
    directions = set(permutations(NPCS, 2)) | {(npc, "investigator") for npc in NPCS}
    assert set(CASE_01_RELATIONSHIPS_V1) == directions
    for npc in NPCS:
        assert set(state.for_npc(npc)) == set(NPCS) - {npc} | {"investigator"}
        assert state.get(npc, "investigator") == NEUTRAL
        assert state.get(npc, npc) is None
        assert state.get("investigator", npc) is None
    assert state.get("haewon", "seonwoo") == RelationshipScores(84, 20, 70)
    assert state.get("seonwoo", "haewon") == RelationshipScores(61, 10, 23)


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        (RelationshipSignalKind.PROMISE_KEPT, RelationshipScores(58, 50, 50)),
        (RelationshipSignalKind.PROMISE_BROKEN, RelationshipScores(38, 50, 50)),
        (RelationshipSignalKind.REPEATED_PRESSURE, RelationshipScores(50, 58, 50)),
        (RelationshipSignalKind.OBSERVED_THREAT, RelationshipScores(50, 50, 58)),
        (RelationshipSignalKind.HELPFUL_SHARE, RelationshipScores(54, 50, 50)),
    ],
)
def test_each_verified_effect_changes_only_one_axis_and_direction(kind, expected):
    initial = RelationshipScores(50, 50, 50)
    relationships = RelationshipState({("npc-a", "npc-b"): initial, ("npc-b", "npc-a"): initial})
    updated = relationships.with_verified_signals([signal(kind, "outcome-1")])

    assert updated.get("npc-a", "npc-b") == expected
    assert updated.get("npc-b", "npc-a") == initial
    assert relationships.get("npc-a", "npc-b") == initial


@pytest.mark.parametrize(
    ("initial", "kind", "expected"),
    [
        (RelationshipScores(96, 4, 9), RelationshipSignalKind.PROMISE_KEPT, (100, 4, 9)),
        (RelationshipScores(5, 4, 9), RelationshipSignalKind.PROMISE_BROKEN, (0, 4, 9)),
        (RelationshipScores(5, 97, 9), RelationshipSignalKind.REPEATED_PRESSURE, (5, 100, 9)),
        (RelationshipScores(5, 4, 95), RelationshipSignalKind.OBSERVED_THREAT, (5, 4, 100)),
    ],
)
def test_effects_clamp_the_changed_axis(initial, kind, expected):
    relationships = RelationshipState({("npc-a", "npc-b"): initial})
    updated = relationships.with_verified_signals([signal(kind, "outcome-1")])
    assert updated.get("npc-a", "npc-b") == RelationshipScores(*expected)


def test_repeated_signal_is_ignored_across_batches_but_distinct_outcomes_count():
    relationships = RelationshipState({("npc-a", "npc-b"): NEUTRAL})
    first = signal(RelationshipSignalKind.REPEATED_PRESSURE, "pressure-1")
    second = signal(RelationshipSignalKind.REPEATED_PRESSURE, "pressure-2")
    updated = relationships.with_verified_signals([first, first])
    replayed = updated.with_verified_signals([first])
    repeated = replayed.with_verified_signals([second])

    assert updated.get("npc-a", "npc-b") == RelationshipScores(50, 8, 0)
    assert replayed.get("npc-a", "npc-b") == RelationshipScores(50, 8, 0)
    assert repeated.get("npc-a", "npc-b") == RelationshipScores(50, 16, 0)


def test_same_share_occurrence_cannot_add_trust_again():
    initial = RelationshipState({("npc-a", "npc-b"): NEUTRAL})
    delivery = signal(RelationshipSignalKind.HELPFUL_SHARE, "stable-origin-and-fragment")
    first = initial.with_verified_signals([delivery])
    retry = first.with_verified_signals([delivery])

    assert first.get("npc-a", "npc-b") == RelationshipScores(54, 0, 0)
    assert retry.get("npc-a", "npc-b") == RelationshipScores(54, 0, 0)


def test_conflicting_promise_outcome_rejects_the_entire_batch():
    relationships = RelationshipState({("npc-a", "npc-b"): NEUTRAL})
    kept = signal(RelationshipSignalKind.PROMISE_KEPT, "promise-1")
    broken = signal(RelationshipSignalKind.PROMISE_BROKEN, "promise-1")

    with pytest.raises(ValueError, match="Conflicting"):
        relationships.with_verified_signals([kept, broken])

    assert relationships.get("npc-a", "npc-b") == NEUTRAL
    updated = relationships.with_verified_signals([broken])
    assert updated.get("npc-a", "npc-b") == RelationshipScores(38, 0, 0)
    with pytest.raises(ValueError, match="Conflicting"):
        updated.with_verified_signals([kept])


@pytest.mark.parametrize(
    "invalid",
    [
        {"kind": "promise_kept"},
        signal(RelationshipSignalKind.PROMISE_KEPT, "unrelated", target="missing"),
        signal(RelationshipSignalKind.PROMISE_KEPT, "self-relation", target="npc-a"),
        signal(RelationshipSignalKind.PROMISE_KEPT, " "),
        VerifiedRelationshipSignal("npc-a", "npc-b", "unknown", "occurrence"),
    ],
)
def test_invalid_signal_does_not_publish_earlier_changes(invalid):
    relationships = RelationshipState({("npc-a", "npc-b"): NEUTRAL})
    valid = signal(RelationshipSignalKind.PROMISE_KEPT, "promise-1")

    with pytest.raises(ValueError):
        relationships.with_verified_signals([valid, invalid])

    assert relationships.get("npc-a", "npc-b") == NEUTRAL
    assert relationships.with_verified_signals([valid]).get("npc-a", "npc-b") == RelationshipScores(
        58, 0, 0
    )


def test_returned_scores_and_changed_sessions_are_isolated(state):
    another_session = RelationshipState(CASE_01_RELATIONSHIPS_V1)
    original = state.get("haewon", "investigator")
    visible = state.for_npc("haewon")
    visible.clear()
    with pytest.raises(FrozenInstanceError):
        original.trust = 100

    kept = signal(
        RelationshipSignalKind.PROMISE_KEPT, "promise-1", source="haewon", target="investigator"
    )
    updated = state.with_verified_signals([kept])
    assert (
        state.get("haewon", "investigator")
        == another_session.get("haewon", "investigator")
        == NEUTRAL
    )
    assert updated.get("haewon", "investigator") == RelationshipScores(58, 0, 0)
    assert another_session.with_verified_signals([kept]).get(
        "haewon", "investigator"
    ) == RelationshipScores(58, 0, 0)


def test_parallel_staging_keeps_the_original_state_unchanged():
    relationships = RelationshipState({("npc-a", "npc-b"): NEUTRAL})
    kept = signal(RelationshipSignalKind.PROMISE_KEPT, "promise-1")
    with ThreadPoolExecutor(max_workers=4) as executor:
        staged = list(executor.map(relationships.with_verified_signals, [[kept]] * 8))

    assert relationships.get("npc-a", "npc-b") == NEUTRAL
    for candidate in staged:
        assert candidate.get("npc-a", "npc-b") == RelationshipScores(58, 0, 0)
        retry = candidate.with_verified_signals([kept])
        assert retry.get("npc-a", "npc-b") == RelationshipScores(58, 0, 0)


def test_explicit_policy_version_replays_stable_relationship_results():
    first = signal(RelationshipSignalKind.PROMISE_KEPT, "promise-1")
    second = signal(RelationshipSignalKind.REPEATED_PRESSURE, "pressure-1")
    initial = {("npc-a", "npc-b"): NEUTRAL}
    live = RelationshipState(initial).with_verified_signals([first]).with_verified_signals([second])
    replayed = RelationshipState(initial, policy_version=live.policy_version).with_verified_signals(
        [first, second]
    )

    assert live.policy_version == RELATIONSHIP_POLICY_VERSION == 1
    assert (
        live.get("npc-a", "npc-b") == replayed.get("npc-a", "npc-b") == RelationshipScores(58, 8, 0)
    )


@pytest.mark.parametrize("version", [0, 2, True, "1"])
def test_unsupported_policy_version_is_rejected(version):
    with pytest.raises(ValueError, match="Unsupported relationship policy version"):
        RelationshipState({}, policy_version=version)


@pytest.mark.parametrize("value", [-1, 101, True, 40.0])
def test_seed_scores_must_be_bounded_integers(value):
    with pytest.raises(ValueError, match="integers from 0 to 100"):
        RelationshipScores(value, 0, 0)
