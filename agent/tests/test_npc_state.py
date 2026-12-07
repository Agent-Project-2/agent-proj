import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from threading import Barrier

import pytest

from agent.app.npc import relationships as relationship_module
from agent.app.npc import state as state_module
from agent.app.npc.contracts import CONTRACTS, ContractError, Contracts, NpcPrincipal
from agent.app.npc.relationships import RelationshipSignalKind, VerifiedRelationshipSignal
from agent.app.npc.state import NpcSession

SESSION_ID = "joint-demo"
CASE_VERSION = "case-01-draft-2"


@pytest.fixture(scope="module")
def contracts():
    return Contracts()


@pytest.fixture
def session(contracts):
    return NpcSession(SESSION_ID, CASE_VERSION, contracts=contracts)


@pytest.fixture
def example():
    return json.loads((CONTRACTS / "examples/case-01-npc.json").read_text(encoding="utf-8"))


def identity(npc_id):
    return {
        "principal": NpcPrincipal(SESSION_ID, npc_id),
        "session_id": SESSION_ID,
        "npc_id": npc_id,
    }


def decision(session, npc_id):
    return session.decision_state(**identity(npc_id))


def memories(session, npc_id, **filters):
    return session.query_memories(**identity(npc_id), **filters)


def beliefs(session, npc_id):
    return {item["beliefId"]: item for item in decision(session, npc_id)["beliefs"]}


def player_event(sequence, action):
    return {
        "type": "player_action_applied",
        "sessionId": SESSION_ID,
        "eventId": f"ev-{sequence}",
        "requestId": f"request-{sequence}",
        "causationEventId": None,
        "sequence": sequence,
        "gameMinute": 840 + sequence,
        "recordedAt": "2026-12-01T00:00:00Z",
        "payload": {"action": action},
    }


def observation(event, npc_id="taeseok", **overrides):
    return {
        "ownerNpcId": npc_id,
        "fragmentId": "observation",
        "sourceActorId": npc_id,
        "originSourceRef": {"type": "event", "id": event["eventId"]},
        "kind": "direct",
        "summary": "현장의 흔적을 관찰했다.",
        "visibility": {"kind": "npc", "npcIds": [npc_id]},
        **overrides,
    }


def present(session, sequence, evidence_id, *, npc_id="taeseok", finding=None):
    event = player_event(
        sequence, {"type": "present_evidence", "evidenceId": evidence_id, "npcId": npc_id}
    )
    row = observation(
        event,
        npc_id,
        sourceActorId="investigator",
        originSourceRef={"type": "evidence", "id": evidence_id},
        kind="official_record",
        summary="조사관이 허용된 기록의 내용을 제시했다.",
    )
    if finding is not None:
        row["finding"] = finding
    session.apply_game_event(event, [row])
    return event, row


@pytest.mark.parametrize(
    ("npc_id", "name", "belief_id"),
    [
        ("taeseok", "강태석", "argument-caused-death"),
        ("yeojin", "한여진", "impostor-suspicion"),
        ("haewon", "윤해원", "fear-of-abandonment"),
        ("seonwoo", "이선우", "argument-caused-death"),
    ],
)
def test_case_seeds_owner_profile_secrets_knowledge_and_beliefs(session, npc_id, name, belief_id):
    value = decision(session, npc_id)
    assert value["profile"]["name"] == name
    assert value["profile"]["traits"] and value["profile"]["goals"]
    for secret in value["profile"]["secrets"]:
        assert secret["secretId"].startswith(f"secret-{npc_id}-")
        assert secret["disclosureConditions"]
    assert value["profile"]["secrets"]
    initial = value["initialKnowledge"]
    assert all(row["ownerNpcId"] == npc_id and row["gameMinute"] == 840 for row in initial)
    assert all(row["receivedEventId"] is None for row in initial)
    assert all(row["originSourceRef"]["id"].startswith(f"account-{npc_id}-") for row in initial)
    assert belief_id in beliefs(session, npc_id)
    assert all(
        ref["id"] in {row["memoryId"] for row in initial}
        for belief in value["beliefs"]
        for ref in belief["basisRefs"]
    )
    assert not memories(session, npc_id, source_ref={"type": "evidence", "id": "E04"})
    assert decision(session, npc_id) == value


def test_views_deny_other_npc_secrets_and_memory_ids_even_with_public_content(session):
    event = player_event(1, {"type": "inspect", "objectId": "office-poster"})
    session.apply_game_event(event, [observation(event, "haewon", visibility={"kind": "public"})])
    own = memories(session, "haewon")[-1]
    caller = identity("yeojin")
    with pytest.raises(ContractError, match="권한") as error:
        session.decision_state(**{**caller, "npc_id": "haewon"})
    assert error.value.code == "FORBIDDEN"
    with pytest.raises(ContractError) as error:
        session.query_memories(**{**caller, "npc_id": "haewon"})
    assert error.value.code == "FORBIDDEN"
    with pytest.raises(ContractError) as error:
        session.memory_details(**caller, memory_id=own["memoryId"])
    assert error.value.code == "FORBIDDEN"
    assert own not in memories(session, "yeojin")
    assert "secret-haewon" not in json.dumps(decision(session, "yeojin"), ensure_ascii=False)


def test_authentication_is_bound_to_session_and_known_npc(session):
    for principal, session_id, npc_id, code in [
        (NpcPrincipal("other", "haewon"), SESSION_ID, "haewon", "SESSION_MISMATCH"),
        (NpcPrincipal(SESSION_ID, "haewon"), "other", "haewon", "SESSION_MISMATCH"),
        (NpcPrincipal(SESSION_ID, "unknown"), SESSION_ID, "unknown", "FORBIDDEN"),
    ]:
        with pytest.raises(ContractError) as error:
            session.query_memories(principal, session_id=session_id, npc_id=npc_id)
        assert error.value.code == code


def test_conversation_is_captured_from_the_approved_player_action(session):
    text = "제가 보호 범위를 지키겠습니다."
    event = player_event(1, {"type": "promise", "npcId": "haewon", "text": text})
    baseline = NpcSession("new-session", CASE_VERSION)
    assert session.apply_game_event(event)
    assert not session.apply_game_event(event)
    [row] = memories(session, "haewon", source_ref={"type": "event", "id": "ev-1"})
    assert (row["summary"], row["kind"], row["direct"], row["sourceActorId"]) == (
        text,
        "conversation",
        True,
        "investigator",
    )
    assert not memories(session, "seonwoo", source_ref=row["originSourceRef"])
    assert not baseline.query_memories(
        NpcPrincipal("new-session", "haewon"),
        session_id="new-session",
        npc_id="haewon",
        source_ref=row["originSourceRef"],
    )


def test_observations_retain_importance_source_and_time(session):
    event = player_event(4, {"type": "inspect", "objectId": "office-board"})
    direct = observation(event, importance=85)
    inference = observation(
        event, fragmentId="inference", kind="inference", summary="출입자를 추측했다.", importance=45
    )
    result = observation(event, fragmentId="result", kind="action_result", importance=70)
    session.apply_game_event(event, [direct, inference, result])
    [memory] = memories(session, "taeseok", kind="direct", min_importance=80)
    details = session.memory_details(**identity("taeseok"), memory_id=memory["memoryId"])
    assert details == {
        "memory": memory,
        "importance": 85,
        "fragmentId": "observation",
        "sequence": 4,
        "recordedAt": event["recordedAt"],
    }
    assert memory["sourceActorId"] == "taeseok"
    assert memory["gameMinute"] == 844 and memory["receivedEventId"] == "ev-4"
    assert memory["direct"] is True
    assert [row["direct"] for row in memories(session, "taeseok", kind="inference")] == [False]
    [row] = memories(session, "taeseok", kind="action_result", min_importance=70)
    assert row["direct"] is True


def test_approved_share_reuses_the_contract_and_keeps_origin_and_sender(session, example):
    shared = example["approvedEvent"]
    source_ref = shared["payload"]["originSourceRef"]
    assert not memories(session, "seonwoo", source_ref=source_ref)
    assert session.apply_game_event(shared)
    [received] = memories(session, "seonwoo", kind="transmitted", source_ref=source_ref)
    assert received["receivedEventId"] == shared["eventId"]
    assert received["sourceActorId"] == "haewon"
    assert received["direct"] is False
    assert received["gameMinute"] == 861
    assert received["visibility"] == {"kind": "npc", "npcIds": ["seonwoo"]}
    assert not memories(session, "haewon", source_ref=source_ref)
    assert not memories(session, "taeseok", source_ref=source_ref)
    assert all(row["direct"] for row in memories(session, "seonwoo", kind="direct"))
    contracts = Contracts()
    contracts.validate(
        "mcp",
        "Result",
        {"name": "get_npc_memory", "outcome": {"kind": "ok", "value": {"memories": [received]}}},
    )


def test_retry_repropagation_and_new_fragment(session, example):
    event = example["approvedEvent"]
    assert session.apply_game_event(event)
    assert not session.apply_game_event(event)
    retransmission = deepcopy(event)
    retransmission.update(eventId="resent", sequence=11)
    retransmission["payload"]["senderNpcId"] = "yeojin"
    assert not session.apply_game_event(retransmission)
    assert session.snapshot()["lastSequence"] == 11

    other_fragment = deepcopy(retransmission)
    other_fragment.update(eventId="new-fragment", sequence=12)
    other_fragment["payload"]["fragmentId"] = "e04-caller-confirmation"
    assert session.apply_game_event(other_fragment)
    source = event["payload"]["originSourceRef"]
    assert len(memories(session, "seonwoo", source_ref=source)) == 2

    conflicting = deepcopy(event)
    conflicting["payload"]["summary"] = "승인된 본문과 다른 내용"
    with pytest.raises(ContractError) as error:
        session.apply_game_event(conflicting)
    assert error.value.code == "REQUEST_CONFLICT"


@pytest.mark.parametrize(
    ("visibility", "source", "code"),
    [
        ({"kind": "server"}, {"type": "evidence", "id": "E04"}, "FORBIDDEN"),
        ({"kind": "investigator"}, {"type": "evidence", "id": "E04"}, "FORBIDDEN"),
        ({"kind": "npc", "npcIds": ["haewon"]}, {"type": "evidence", "id": "E04"}, "FORBIDDEN"),
        (
            {"kind": "npc", "npcIds": ["seonwoo"]},
            {"type": "case_record", "id": "truth"},
            "FORBIDDEN",
        ),
        (
            {"kind": "npc", "npcIds": ["seonwoo"]},
            {"type": "memory", "id": "initial-haewon-last-encounter"},
            "FORBIDDEN",
        ),
        (
            {"kind": "npc", "npcIds": ["seonwoo"]},
            {"type": "memory", "id": "secret-haewon-current-responsibility"},
            "FORBIDDEN",
        ),
        ({"kind": "public"}, {"type": "evidence", "id": "E04"}, "FORBIDDEN"),
        ({"kind": "npc"}, {"type": "evidence", "id": "E04"}, "INVALID_REQUEST"),
    ],
)
def test_rejected_transfers_cannot_expose_secrets_or_change_checkpoint(
    session, example, visibility, source, code
):
    event = example["approvedEvent"]
    event["payload"].update(visibility=visibility, originSourceRef=source)
    with pytest.raises(ContractError) as error:
        session.apply_game_event(event)
    assert error.value.code == code
    assert session.snapshot()["entries"] == []


def test_nonshare_event_cannot_impersonate_an_npc_sender(session):
    event = player_event(1, {"type": "inspect", "objectId": "poster"})
    forged = observation(event, "seonwoo", kind="transmitted", sourceActorId="haewon")
    with pytest.raises(ContractError) as error:
        session.apply_game_event(event, [forged])
    assert error.value.code == "FORBIDDEN"
    assert session.snapshot()["lastSequence"] == 0


@pytest.mark.parametrize(
    ("override", "code"),
    [
        ({"importance": True}, "INVALID_REQUEST"),
        ({"importance": 101}, "INVALID_REQUEST"),
        ({"kind": "unknown"}, "INVALID_REQUEST"),
        ({"summary": ""}, "INVALID_REQUEST"),
        ({"ownerNpcId": "unknown"}, "FORBIDDEN"),
        ({"visibility": {"kind": "server"}}, "FORBIDDEN"),
        ({"originSourceRef": {"type": "case_record", "id": "truth"}}, "FORBIDDEN"),
        ({"originSourceRef": {"type": "memory", "id": "memory-unknown"}}, "FORBIDDEN"),
    ],
)
def test_invalid_observation_rejects_batch_atomically(session, override, code):
    event = player_event(1, {"type": "inspect", "objectId": "office-poster"})
    initial = memories(session, "taeseok")
    good = observation(event, fragmentId="good")
    bad = observation(event, fragmentId="bad", **override)
    with pytest.raises(ContractError) as error:
        session.apply_game_event(event, [good, bad])
    assert error.value.code == code
    assert memories(session, "taeseok") == initial
    assert session.snapshot()["lastSequence"] == 0
    assert session.apply_game_event(event, [good])


def test_target_and_refutation_must_match_approved_evidence(session):
    event = player_event(1, {"type": "present_evidence", "npcId": "haewon", "evidenceId": "E12"})
    invalid = observation(
        event,
        originSourceRef={"type": "evidence", "id": "E12"},
        kind="official_record",
        finding="earlier-injury-ruled-out",
    )
    for fields in (invalid, {key: value for key, value in invalid.items() if key != "finding"}):
        with pytest.raises(ContractError) as error:
            session.apply_game_event(event, [fields])
        assert error.value.code == "FORBIDDEN"
    with pytest.raises(ContractError) as error:
        present(session, 2, "E04", finding="earlier-injury-ruled-out")
    assert error.value.code == "FORBIDDEN"
    assert session.snapshot()["lastSequence"] == 0


@pytest.mark.parametrize("order", [("E05", "E12"), ("E12", "E05")])
def test_belief_changes_only_after_the_required_official_findings(session, order):
    key = "argument-caused-death"
    before = beliefs(session, "taeseok")[key]
    others_before = beliefs(session, "seonwoo")
    present(session, 1, "E04")
    present(session, 2, "E12")  # An authorized view may omit the actual finding.
    assert beliefs(session, "taeseok")[key] == before
    finding = {"E05": "clinic-alibi-confirmed", "E12": "earlier-injury-ruled-out"}
    present(session, 3, order[0], finding=finding[order[0]])
    assert beliefs(session, "taeseok")[key] == before
    event, row = present(session, 4, order[1], finding=finding[order[1]])
    assert not session.apply_game_event(event, [row])
    updated = beliefs(session, "taeseok")[key]
    assert updated["status"] == "revised" and updated["summary"] != before["summary"]
    basis = {
        session.memory_details(**identity("taeseok"), memory_id=ref["id"])["memory"][
            "receivedEventId"
        ]
        for ref in updated["basisRefs"]
    }
    assert basis == {"ev-3", "ev-4"}
    assert beliefs(session, "seonwoo") == others_before
    assert decision(session, "taeseok")["profile"]["secrets"]


def test_mere_rumor_cannot_revise_a_belief(session, example):
    event = example["approvedEvent"]
    event["payload"]["originSourceRef"]["id"] = "E12"
    initial = beliefs(session, "seonwoo")
    session.apply_game_event(event)
    assert beliefs(session, "seonwoo") == initial
    present(session, 11, "E12", npc_id="seonwoo", finding="earlier-injury-ruled-out")
    assert beliefs(session, "seonwoo")["argument-caused-death"]["status"] == "revised"


def test_partial_e09_needs_certified_survival_and_does_not_disclose_current_identity(session):
    present(session, 1, "E06", npc_id="yeojin", finding="victim-identity-confirmed")
    present(session, 2, "E07", npc_id="yeojin", finding="past-verdict-record-confirmed")
    present(session, 3, "E09", npc_id="yeojin")
    assert beliefs(session, "yeojin")["impostor-suspicion"]["status"] == "revised"
    assert beliefs(session, "yeojin")["past-verdict-doubt"]["status"] == "held"
    present(session, 4, "E09", npc_id="yeojin", finding="past-survival-confirmed")
    assert beliefs(session, "yeojin")["past-verdict-doubt"]["status"] == "revised"
    assert "실제 한지우" not in json.dumps(decision(session, "yeojin"), ensure_ascii=False)


def test_contract_context_uses_owned_state_and_authorized_external_fields(session, example):
    interview = example["interview"]
    seeds = example["seed"]["npcs"]["haewon"]
    principal = NpcPrincipal(SESSION_ID, "haewon")
    candidate = seeds["shareCandidates"][0]
    context = session.context(
        principal, interview, relationships=seeds["relationships"], share_candidates=[candidate]
    )
    assert context["profile"]["npcId"] == "haewon"
    assert "secrets" not in context["profile"]
    assert all(row["ownerNpcId"] == "haewon" for row in context["memories"])
    assert context["shareCandidates"] == [candidate]
    context["memories"].clear()
    assert memories(session, "haewon")
    with pytest.raises(ContractError) as error:
        session.context(
            principal, interview, relationships=example["seed"]["npcs"]["seonwoo"]["relationships"]
        )
    assert error.value.code == "FORBIDDEN"
    candidate["sourceRef"] = {"type": "case_record", "id": "truth"}
    with pytest.raises(ContractError) as error:
        session.context(principal, interview, share_candidates=[candidate])
    assert error.value.code == "FORBIDDEN"
    with pytest.raises(ContractError) as error:
        session.context(principal, {**interview, "caseVersion": "new"})
    assert error.value.code == "FORBIDDEN"


def test_serialized_snapshot_restores_memory_belief_and_duplicate_watermark(session, example):
    shared = example["approvedEvent"]
    session.apply_game_event(shared)
    present(session, 11, "E05", finding="clinic-alibi-confirmed")
    event, row = present(session, 12, "E12", finding="earlier-injury-ruled-out")
    wire = json.loads(json.dumps(session.snapshot(), ensure_ascii=False))
    assert (wire["caseVersion"], wire["snapshotVersion"]) == (CASE_VERSION, 2)
    restored = NpcSession.restore(wire, session_id=SESSION_ID, case_version=CASE_VERSION)
    assert restored.snapshot() == wire
    for npc_id in ("haewon", "seonwoo", "taeseok", "yeojin"):
        assert decision(restored, npc_id) == decision(session, npc_id)
        assert memories(restored, npc_id) == memories(session, npc_id)
    assert not restored.apply_game_event(event, [row])
    assert not restored.apply_game_event(shared)
    resent = deepcopy(shared)
    resent.update(eventId="late-transfer", sequence=13)
    assert not restored.apply_game_event(resent)
    assert restored.snapshot()["lastSequence"] == 13
    assert session.snapshot()["lastSequence"] == 12


def test_new_session_rejects_retired_case_version():
    with pytest.raises(ContractError) as error:
        NpcSession(SESSION_ID, "case-01-draft-1")
    assert error.value.code == "STALE_STATE"


@pytest.mark.parametrize("snapshot_version", [1, 2])
@pytest.mark.parametrize("expected_version", [CASE_VERSION, "case-01-draft-1"])
def test_restore_rejects_retired_case_before_replay(
    session, example, snapshot_version, expected_version, monkeypatch
):
    session.apply_game_event(example["approvedEvent"])
    current = session.snapshot()
    before = decision(session, "seonwoo")
    event = player_event(1, {"type": "question", "npcId": "dohyeon", "text": "무엇을 보았나요?"})
    old = {
        "snapshotVersion": snapshot_version,
        "sessionId": SESSION_ID,
        "caseId": "case-01",
        "caseVersion": "case-01-draft-1",
        "lastSequence": 1,
        "entries": [{"event": event, "observations": [observation(event, "dohyeon")]}],
    }
    if snapshot_version == 2:
        old.update(relationshipPolicyVersion=1, relationshipSeedVersion=1, legacyThroughSequence=0)
    original = json.dumps(old, ensure_ascii=False)

    def fail_on_replay(*args, **kwargs):
        pytest.fail("An incompatible case snapshot must be rejected before replay.")

    monkeypatch.setattr(NpcSession, "apply_game_event", fail_on_replay)
    with pytest.raises(ContractError) as error:
        NpcSession.restore(old, session_id=SESSION_ID, case_version=expected_version)
    assert error.value.code == "STALE_STATE"
    assert json.dumps(old, ensure_ascii=False) == original
    assert session.snapshot() == current
    assert decision(session, "seonwoo") == before


def test_restore_checks_version_session_content_and_sequence(session, example):
    session.apply_game_event(example["approvedEvent"])
    wire = session.snapshot()
    for override, code in [
        ({"sessionId": "other"}, "SESSION_MISMATCH"),
        ({"caseVersion": "other"}, "STALE_STATE"),
        ({"caseId": "other"}, "STALE_STATE"),
        ({"snapshotVersion": 3}, "INVALID_REQUEST"),
        ({"lastSequence": 20}, "INVALID_REQUEST"),
        ({"entries": wire["entries"] * 2}, "INVALID_REQUEST"),
        ({"entries": [{"event": {}, "observations": []}]}, "INVALID_REQUEST"),
    ]:
        with pytest.raises(ContractError) as error:
            NpcSession.restore(
                {**wire, **override}, session_id=SESSION_ID, case_version=CASE_VERSION
            )
        assert error.value.code == code
    bad_event = player_event(9, {"type": "inspect", "objectId": "office-poster"})
    with pytest.raises(ContractError) as error:
        session.apply_game_event(bad_event)
    assert error.value.code == "STALE_STATE"
    with pytest.raises(ContractError) as error:
        session.apply_game_event({**bad_event, "sessionId": "other"})
    assert error.value.code == "SESSION_MISMATCH"


def test_duplicate_fragment_in_same_event_is_atomic(session):
    event = player_event(1, {"type": "inspect", "objectId": "office-poster"})
    row = observation(event)
    with pytest.raises(ContractError) as error:
        session.apply_game_event(event, [row, row])
    assert error.value.code == "REQUEST_CONFLICT"
    assert session.snapshot()["lastSequence"] == 0


def test_concurrent_retries_apply_once(session, example):
    with ThreadPoolExecutor(max_workers=4) as executor:
        applied = list(executor.map(session.apply_game_event, [example["approvedEvent"]] * 8))
    assert sum(applied) == 1
    assert len(session.snapshot()["entries"]) == 1


def test_private_seed_changes_to_returned_copies_do_not_affect_any_session(session):
    value = decision(session, "haewon")
    value["profile"]["secrets"].clear()
    value["initialKnowledge"].clear()
    value["beliefs"][0]["status"] = "revised"
    fresh = NpcSession("fresh", CASE_VERSION)
    assert fresh.decision_state(
        NpcPrincipal("fresh", "haewon"), session_id="fresh", npc_id="haewon"
    ) == decision(session, "haewon")
    assert decision(session, "haewon")["profile"]["secrets"]
    assert beliefs(session, "haewon")["fear-of-abandonment"]["status"] == "held"


def test_approved_transfer_appears_in_next_contract_context(session, example):
    principal = NpcPrincipal(SESSION_ID, "seonwoo")
    interview = {
        **example["interview"],
        "npcId": "seonwoo",
        "gameMinute": 862,
        "action": {"type": "question", "npcId": "seonwoo", "text": "자백 시각을 어떻게 보세요?"},
        "presentedEvidence": None,
    }
    origin = example["approvedEvent"]["payload"]["originSourceRef"]
    assert all(
        row["originSourceRef"] != origin
        for row in session.context(principal, interview)["memories"]
    )
    session.apply_game_event(example["approvedEvent"])
    [memory] = [
        row
        for row in session.context(principal, interview)["memories"]
        if row["originSourceRef"] == origin
    ]
    assert memory["kind"] == "transmitted" and memory["sourceActorId"] == "haewon"


def relationship(session, npc, target):
    return session.get_relationship(**identity(npc), target_actor_id=target)


def transfer(first, sequence, sender, recipient, *, cause=None, audience=None, **fragment):
    event = deepcopy(first)
    event.update(
        sequence=sequence, eventId=f"share-{sequence}", requestId=f"request-share-{sequence}"
    )
    event["causationEventId"] = "ev-player-e04" if cause is None else cause["eventId"]
    event["payload"].update(
        senderNpcId=sender,
        recipientNpcId=recipient,
        visibility={"kind": "npc", "npcIds": [recipient] if audience is None else audience},
        **fragment,
    )
    return event


def helpful(event):
    data = event["payload"]
    origin = data["originSourceRef"]
    return VerifiedRelationshipSignal(
        data["recipientNpcId"],
        data["senderNpcId"],
        RelationshipSignalKind.HELPFUL_SHARE,
        "/".join((origin["type"], origin["id"], data["fragmentId"])),
    )


def candidate(event, recipient):
    data = event["payload"]
    return {
        "recipientNpcId": recipient,
        "sourceRef": data["originSourceRef"],
        "fragmentId": data["fragmentId"],
    }


def interview_for(example, npc):
    return {
        **example["interview"],
        "npcId": npc,
        "action": {"type": "question", "npcId": npc, "text": "원출처를 확인할 수 있나요?"},
        "presentedEvidence": None,
    }


def test_session_relationship_projection_rejects_spoofed_state(session, example):
    principal = identity("haewon")["principal"]
    current = relationship(session, "haewon", "seonwoo")
    reverse = relationship(session, "seonwoo", "haewon")
    assert current["trust"] == 84 and reverse["trust"] == 61
    Contracts().validate(
        "mcp",
        "Result",
        {
            "name": "get_relationship",
            "outcome": {"kind": "ok", "value": {"relationship": current}},
        },
    )
    view = session.context(principal, example["interview"], relationships=[current])
    assert len(view["relationships"]) == 4 and current in view["relationships"]
    view["relationships"][0]["trust"] = 0
    assert relationship(session, "haewon", "seonwoo") == current
    with pytest.raises(ContractError, match="현재 세션의 관계"):
        session.context(principal, example["interview"], relationships=[{**current, "trust": 0}])
    with pytest.raises(ContractError, match="이 NPC의 상태"):
        session.get_relationship(
            principal, session_id=SESSION_ID, npc_id="seonwoo", target_actor_id="haewon"
        )
    with pytest.raises(ContractError) as exc:
        session.get_relationship(
            principal, session_id="other", npc_id="haewon", target_actor_id="seonwoo"
        )
    assert exc.value.code == "SESSION_MISMATCH"


def test_helpful_effect_and_memory_are_atomic_on_concurrent_retries(session, example):
    event = example["approvedEvent"]
    effect = helpful(event)

    def apply(_):
        return session.apply_game_event(event, relationship_signals=[effect])

    with ThreadPoolExecutor(max_workers=4) as executor:
        assert sum(executor.map(apply, range(8))) == 1
    assert relationship(session, "seonwoo", "haewon")["trust"] == 65
    assert relationship(session, "haewon", "seonwoo")["trust"] == 84
    assert len(memories(session, "seonwoo", source_ref=event["payload"]["originSourceRef"])) == 1
    before = session.snapshot()
    with pytest.raises(ContractError) as exc:
        session.apply_game_event(event)
    assert exc.value.code == "REQUEST_CONFLICT"
    assert session.snapshot() == before


def test_approved_series_and_semantic_retries_do_not_lose_relationship_updates(session):
    action = {"type": "question", "npcId": "haewon", "text": "다시 확인하겠습니다."}
    first = VerifiedRelationshipSignal(
        "haewon", "investigator", RelationshipSignalKind.REPEATED_PRESSURE, "pressure-1"
    )
    second = VerifiedRelationshipSignal(
        "haewon", "investigator", RelationshipSignalKind.REPEATED_PRESSURE, "pressure-2"
    )
    assert session.apply_game_event(player_event(1, action), relationship_signals=[first])
    assert session.apply_game_event(player_event(2, action), relationship_signals=[first])

    def apply(sequence):
        effect = second if sequence == 3 else first
        return session.apply_game_event(
            player_event(sequence, action), relationship_signals=[effect]
        )

    with ThreadPoolExecutor(max_workers=4) as executor:
        assert sum(executor.map(apply, [1, 2, 3, 1, 2, 3])) == 1
    assert relationship(session, "haewon", "investigator")["conflict"] == 16
    assert session.snapshot()["lastSequence"] == 3


@pytest.mark.parametrize("cycle_length", [2, 3])
def test_two_and_three_npc_cycles_have_no_additional_effect(session, example, cycle_length):
    actors = ["haewon", "seonwoo", "yeojin"]
    first = transfer(example["approvedEvent"], 1, *actors[:2], audience=actors)
    assert session.apply_game_event(first, relationship_signals=[helpful(first)])
    same = transfer(first, 2, "taeseok", "seonwoo", audience=actors)
    assert not session.apply_game_event(same, relationship_signals=[helpful(same)])
    assert relationship(session, "seonwoo", "taeseok")["trust"] == 75

    sender, parent = "seonwoo", first
    if cycle_length == 3:
        parent = transfer(first, 3, "seonwoo", "yeojin", cause=first, audience=actors)
        assert session.apply_game_event(parent, relationship_signals=[helpful(parent)])
        sender = "yeojin"

    cycle = transfer(first, 4, sender, "haewon", cause=parent, audience=actors)
    prior = relationship(session, "haewon", sender)
    assert not session.apply_game_event(cycle, relationship_signals=[helpful(cycle)])
    assert not memories(session, "haewon", source_ref=first["payload"]["originSourceRef"])
    assert relationship(session, "haewon", sender) == prior
    assert session.snapshot()["entries"][-1]["event"] == cycle


@pytest.mark.parametrize(
    "change",
    [
        "widen-audience",
        "missing-parent",
        "new-summary",
        "new-fragment",
        "new-source",
        "parent-as-origin",
        "receipt-as-origin",
        "wrong-parent",
    ],
)
def test_relay_cannot_launder_scope_or_provenance(session, example, change):
    first = transfer(
        example["approvedEvent"], 1, "haewon", "seonwoo", audience=["seonwoo", "yeojin"]
    )
    assert session.apply_game_event(first)
    forwarded = transfer(first, 2, "seonwoo", "yeojin", cause=first)
    data = forwarded["payload"]
    if change == "widen-audience":
        data["visibility"]["npcIds"].append("taeseok")
    elif change == "missing-parent":
        forwarded["causationEventId"] = "ev-player-e04"
    elif change == "new-summary":
        data["summary"] = "다른 허가가 필요한 내용"
    elif change == "new-fragment":
        data["fragmentId"] = "replacement-fragment"
    elif change == "new-source":
        data["originSourceRef"] = {"type": "evidence", "id": "E09"}
    elif change == "parent-as-origin":
        data["originSourceRef"] = {"type": "event", "id": first["eventId"]}
    elif change == "receipt-as-origin":
        [receipt] = memories(
            session, "seonwoo", kind="transmitted", source_ref=data["originSourceRef"]
        )
        data["originSourceRef"] = {"type": "memory", "id": receipt["memoryId"]}
    elif change == "wrong-parent":
        forwarded["causationEventId"] = "unknown-parent"
    before = session.snapshot()
    with pytest.raises(ContractError) as exc:
        session.apply_game_event(forwarded, relationship_signals=[helpful(forwarded)])
    assert exc.value.code == "FORBIDDEN"
    assert session.snapshot() == before
    assert not memories(session, "yeojin", source_ref=data["originSourceRef"])


def test_approved_relay_keeps_origin_and_narrowed_audience(session, example):
    first = transfer(
        example["approvedEvent"], 1, "haewon", "seonwoo", audience=["seonwoo", "yeojin"]
    )
    later = transfer(first, 2, "seonwoo", "yeojin", cause=first)
    assert session.apply_game_event(first)
    allowed = candidate(first, "yeojin")
    assert session.context(
        identity("seonwoo")["principal"],
        interview_for(example, "seonwoo"),
        share_candidates=[allowed],
    )["shareCandidates"] == [allowed]
    assert session.apply_game_event(later)
    [memory] = memories(session, "yeojin", source_ref=first["payload"]["originSourceRef"])
    assert memory["sourceActorId"] == "seonwoo" and not memory["direct"]
    assert memory["receivedEventId"] == later["eventId"]
    assert memory["visibility"] == {"kind": "npc", "npcIds": ["yeojin"]}
    last = session.snapshot()["entries"][-1]["event"]
    assert last == later and last["causationEventId"] == first["eventId"]
    assert last["payload"]["fragmentId"] == first["payload"]["fragmentId"]


def test_distinct_origins_valid_new_fragments_and_direct_experience_remain_separate(
    session, example
):
    first = transfer(example["approvedEvent"], 1, "haewon", "seonwoo")
    source = first["payload"]["originSourceRef"]
    fragment = first["payload"]["fragmentId"]
    assert session.apply_game_event(first)
    action = player_event(2, {"type": "inspect", "objectId": "poster"})
    official = observation(action, "seonwoo", originSourceRef=source, fragmentId="other-fragment")
    direct = observation(action, "seonwoo", originSourceRef=source, fragmentId=fragment)
    assert session.apply_game_event(action, [official, direct])
    new = transfer(first, 3, "seonwoo", "yeojin", cause=first, fragmentId="other-fragment")
    assert session.apply_game_event(new)
    independent = transfer(
        first, 4, "haewon", "seonwoo", originSourceRef={"type": "statement", "id": "independent"}
    )
    assert session.apply_game_event(independent)
    assert {row["kind"] for row in memories(session, "seonwoo", source_ref=source)} == {
        "direct",
        "transmitted",
    }
    assert (
        len(memories(session, "seonwoo", source_ref=independent["payload"]["originSourceRef"])) == 1
    )


def test_invalid_signal_leaves_official_findings_and_journal_unapplied(session):
    present(session, 1, "E05", finding="clinic-alibi-confirmed")
    before = session.snapshot()
    prior = beliefs(session, "taeseok")
    evidence = player_event(
        2, {"type": "present_evidence", "npcId": "taeseok", "evidenceId": "E12"}
    )
    row = observation(
        evidence,
        "taeseok",
        kind="official_record",
        originSourceRef={"type": "evidence", "id": "E12"},
        finding="earlier-injury-ruled-out",
    )
    kept = VerifiedRelationshipSignal(
        "taeseok", "investigator", RelationshipSignalKind.PROMISE_KEPT, "promise-1"
    )
    conflicting = VerifiedRelationshipSignal(
        "taeseok", "investigator", RelationshipSignalKind.PROMISE_BROKEN, "promise-1"
    )
    with pytest.raises(ContractError):
        session.apply_game_event(evidence, [row], relationship_signals=[kept, conflicting])
    assert session.snapshot() == before and beliefs(session, "taeseok") == prior
    assert not memories(session, "taeseok", source_ref=row["originSourceRef"])
    assert relationship(session, "taeseok", "investigator")["trust"] == 50
    assert session.apply_game_event(evidence, [row], relationship_signals=[kept])
    assert beliefs(session, "taeseok")["argument-caused-death"]["status"] == "revised"
    assert relationship(session, "taeseok", "investigator")["trust"] == 58


def test_wrong_share_effect_cannot_mark_delivery_or_relationship(session, example):
    event = example["approvedEvent"]
    spoof = VerifiedRelationshipSignal(
        "haewon", "seonwoo", RelationshipSignalKind.HELPFUL_SHARE, "fake"
    )
    before = session.snapshot()
    with pytest.raises(ContractError) as exc:
        session.apply_game_event(event, relationship_signals=[spoof])
    assert exc.value.code == "FORBIDDEN"
    assert session.snapshot() == before
    assert session.apply_game_event(event, relationship_signals=[helpful(event)])


def test_private_v2_round_trip_replays_relationships_and_cycle_guards(session, example):
    audience = ["haewon", "seonwoo"]
    first = transfer(example["approvedEvent"], 1, *audience, audience=audience)
    assert session.apply_game_event(first, relationship_signals=[helpful(first)])
    wire = json.loads(json.dumps(session.snapshot()))
    assert wire["snapshotVersion"] == 2
    assert wire["relationshipPolicyVersion"] == wire["relationshipSeedVersion"] == 1
    restored = NpcSession.restore(wire, session_id=SESSION_ID, case_version=CASE_VERSION)
    assert restored.snapshot() == wire
    assert relationship(restored, "seonwoo", "haewon") == relationship(session, "seonwoo", "haewon")
    assert not restored.apply_game_event(first, relationship_signals=[helpful(first)])
    cycle = transfer(first, 2, "seonwoo", "haewon", cause=first, audience=audience)
    assert not restored.apply_game_event(cycle, relationship_signals=[helpful(cycle)])
    assert not memories(restored, "haewon", source_ref=first["payload"]["originSourceRef"])
    for field in ("relationshipSeedVersion", "relationshipPolicyVersion"):
        with pytest.raises(ContractError) as exc:
            NpcSession.restore(
                {**wire, field: 99}, session_id=SESSION_ID, case_version=CASE_VERSION
            )
        assert exc.value.code == "INVALID_REQUEST"


def test_legacy_v1_preserves_old_deliveries_without_retroactive_effects(session, example):
    first = transfer(example["approvedEvent"], 1, "haewon", "seonwoo")
    old_return = transfer(first, 2, "seonwoo", "haewon")
    v1 = {
        "snapshotVersion": 1,
        "sessionId": SESSION_ID,
        "caseId": "case-01",
        "caseVersion": CASE_VERSION,
        "lastSequence": 2,
        "entries": [{"event": event, "observations": []} for event in (first, old_return)],
    }
    restored = NpcSession.restore(v1, session_id=SESSION_ID, case_version=CASE_VERSION)
    assert len(memories(restored, "haewon", source_ref=first["payload"]["originSourceRef"])) == 1
    assert relationship(restored, "seonwoo", "haewon")["trust"] == 61
    assert relationship(restored, "haewon", "seonwoo")["trust"] == 84
    assert not restored.apply_game_event(first)
    wire = json.loads(json.dumps(restored.snapshot()))
    assert wire["snapshotVersion"] == 2 and wire["legacyThroughSequence"] == 2
    assert (
        NpcSession.restore(wire, session_id=SESSION_ID, case_version=CASE_VERSION).snapshot()
        == wire
    )
    tampered = deepcopy(wire)
    tampered["entries"][0]["relationshipSignals"] = [
        {
            "from_npc_id": "seonwoo",
            "to_actor_id": "haewon",
            "kind": "helpful_share",
            "occurrence_id": helpful(first).occurrence_id,
        }
    ]
    with pytest.raises(ContractError):
        NpcSession.restore(tampered, session_id=SESSION_ID, case_version=CASE_VERSION)


def test_legacy_unverified_audience_cannot_authorize_new_relay(example):
    first = transfer(example["approvedEvent"], 1, "haewon", "seonwoo")
    old_relay = transfer(first, 2, "seonwoo", "yeojin", cause=first, audience=["yeojin", "taeseok"])
    v1 = {
        "snapshotVersion": 1,
        "sessionId": SESSION_ID,
        "caseId": "case-01",
        "caseVersion": CASE_VERSION,
        "lastSequence": 2,
        "entries": [{"event": event, "observations": []} for event in (first, old_relay)],
    }
    restored = NpcSession.restore(v1, session_id=SESSION_ID, case_version=CASE_VERSION)
    wire = restored.snapshot()
    restored = NpcSession.restore(wire, session_id=SESSION_ID, case_version=CASE_VERSION)
    assert memories(restored, "yeojin", source_ref=first["payload"]["originSourceRef"])
    blocked = transfer(first, 3, "yeojin", "taeseok", cause=old_relay)
    with pytest.raises(ContractError) as exc:
        restored.apply_game_event(blocked)
    assert exc.value.code == "FORBIDDEN"
    assert restored.snapshot() == wire
    assert not restored.context(
        identity("yeojin")["principal"],
        interview_for(example, "yeojin"),
        share_candidates=[candidate(first, "taeseok")],
    )["shareCandidates"]


def test_same_decision_double_uses_approved_e04_memory_and_relationship(session, example):
    def decide(context):
        """Test double for checking the evidence of a judgment, without an LLM."""
        senders = {row["toActorId"]: row["trust"] for row in context["relationships"]}
        permitted = [
            row
            for row in context["memories"]
            if row["kind"] == "transmitted"
            and row["receivedEventId"]
            and senders.get(row["sourceActorId"], 0) >= 60
        ]
        if not permitted:
            return {"choice": "withhold"}
        memory = permitted[0]
        return {
            "choice": "verify_source",
            "basis": memory["memoryId"],
            "source": memory["originSourceRef"],
        }

    npc = "seonwoo"
    principal = identity(npc)["principal"]
    interview = interview_for(example, npc)
    event = example["approvedEvent"]
    before = session.context(principal, interview)
    assert decide(before) == {"choice": "withhold"}
    assert session.apply_game_event(event, relationship_signals=[helpful(event)])
    after = session.context(principal, interview)
    [memory] = memories(session, npc, source_ref=event["payload"]["originSourceRef"])
    assert decide(after) == {
        "choice": "verify_source",
        "basis": memory["memoryId"],
        "source": {"type": "evidence", "id": "E04"},
    }
    assert before["interview"] == after["interview"] and before["beliefs"] == after["beliefs"]

    def sender_trust(context):
        return next(
            row["trust"] for row in context["relationships"] if row["toActorId"] == "haewon"
        )

    assert (sender_trust(before), sender_trust(after)) == (61, 65)
    assert sender_trust(after) == relationship(session, npc, "haewon")["trust"]
    other = session.context(identity("yeojin")["principal"], interview_for(example, "yeojin"))
    assert decide(other) == {"choice": "withhold"}


def test_high_trust_and_protection_cannot_expand_protected_share_scope(session, example):
    first = transfer(
        example["approvedEvent"],
        1,
        "haewon",
        "seonwoo",
        originSourceRef={"type": "evidence", "id": "E09"},
        fragmentId="e09-approved-excerpt",
        summary="보호기관 기록의 허용된 발췌.",
    )
    principal = identity("seonwoo")["principal"]
    interview = interview_for(example, "seonwoo")
    assert relationship(session, "seonwoo", "taeseok")["trust"] == 75
    assert relationship(session, "seonwoo", "taeseok")["protectiveness"] == 80
    assert session.apply_game_event(first)
    assert not session.context(principal, interview)["shareCandidates"]
    assert not session.context(
        principal, interview, share_candidates=[candidate(first, "taeseok")]
    )["shareCandidates"]
    unauthorized = transfer(first, 2, "seonwoo", "taeseok", cause=first)
    with pytest.raises(ContractError) as exc:
        session.apply_game_event(unauthorized)
    assert exc.value.code == "FORBIDDEN"


def test_independent_fragment_cannot_cite_another_npcs_receipt(session, example):
    root = transfer(example["approvedEvent"], 1, "haewon", "seonwoo")
    assert session.apply_game_event(root)
    action = player_event(2, {"type": "inspect", "objectId": "poster"})
    source = {"type": "event", "id": action["eventId"]}
    sighting = observation(action, "yeojin", fragmentId="sighting")
    assert session.apply_game_event(action, [sighting])
    wrong_parent = transfer(
        root,
        3,
        "yeojin",
        "taeseok",
        cause=root,
        originSourceRef=source,
        fragmentId="sighting",
        summary=sighting["summary"],
    )
    before = session.snapshot()
    with pytest.raises(ContractError) as rejected:
        session.apply_game_event(wrong_parent, relationship_signals=[helpful(wrong_parent)])
    assert rejected.value.code == "FORBIDDEN"
    assert session.snapshot() == before
    correct_parent = {**wrong_parent, "causationEventId": action["eventId"]}
    assert session.apply_game_event(correct_parent)
    assert len(memories(session, "taeseok", source_ref=source)) == 1


def test_root_share_cannot_be_its_own_cause(session, example):
    root = example["approvedEvent"]
    cyclic = {**root, "causationEventId": root["eventId"]}
    before = session.snapshot()
    with pytest.raises(ContractError) as rejected:
        session.apply_game_event(cyclic, relationship_signals=[helpful(cyclic)])
    assert rejected.value.code == "FORBIDDEN"
    assert session.snapshot() == before
    assert session.apply_game_event(root)


def test_four_npc_cycle_and_two_paths_to_one_recipient(session, example):
    a, b, c, d = audience = ["haewon", "seonwoo", "yeojin", "taeseok"]
    root = transfer(example["approvedEvent"], 1, a, b, audience=audience)
    one_path = transfer(root, 2, b, c, cause=root, audience=audience)
    third = transfer(root, 3, c, d, cause=one_path, audience=audience)
    another_path = transfer(root, 4, b, d, cause=root, audience=audience)
    cycle = transfer(root, 5, d, a, cause=third, audience=audience)
    source = root["payload"]["originSourceRef"]
    for event in (root, one_path, third):
        assert session.apply_game_event(event, relationship_signals=[helpful(event)])
    unchanged = [relationship(session, d, b), relationship(session, a, d)]
    for event in (another_path, cycle):
        assert not session.apply_game_event(event, relationship_signals=[helpful(event)])
    assert [relationship(session, d, b), relationship(session, a, d)] == unchanged
    assert [len(memories(session, npc, source_ref=source)) for npc in audience] == [0, 1, 1, 1]
    assert [memory["receivedEventId"] for memory in memories(session, d, source_ref=source)] == [
        third["eventId"]
    ]
    assert session.snapshot()["lastSequence"] == 5
    rejected = transfer(root, 6, d, a, cause=another_path, audience=audience)
    before = session.snapshot()
    with pytest.raises(ContractError) as error:
        session.apply_game_event(rejected)
    assert error.value.code == "FORBIDDEN"
    assert session.snapshot() == before


def test_memory_return_value_distinguishes_rule_effects_and_no_effects(session, example):
    npc = "haewon"
    other = "seonwoo"
    action = {"type": "end_interview", "npcId": npc}
    effect = VerifiedRelationshipSignal(
        npc, "investigator", RelationshipSignalKind.PROMISE_KEPT, "kept-1"
    )
    first = player_event(1, action)
    original_memories = memories(session, npc)
    assert not session.apply_game_event(first, relationship_signals=[effect])
    assert relationship(session, npc, "investigator")["trust"] == 58
    assert memories(session, npc) == original_memories
    cursor = session.snapshot()
    assert not session.apply_game_event(first, relationship_signals=[effect])
    assert session.snapshot() == cursor
    assert not session.apply_game_event(player_event(2, action), relationship_signals=[effect])
    assert relationship(session, npc, "investigator")["trust"] == 58
    assert session.snapshot()["lastSequence"] == 2
    assert memories(session, npc) == original_memories

    share = example["approvedEvent"]
    assert session.apply_game_event(share)
    source = share["payload"]["originSourceRef"]
    assert len(memories(session, other, source_ref=source)) == 1
    assert relationship(session, other, npc)["trust"] == 61
    another = transfer(share, 11, npc, other, fragmentId="second-excerpt")
    assert session.apply_game_event(another, relationship_signals=[helpful(another)])
    assert len(memories(session, other, source_ref=source)) == 2
    assert relationship(session, other, npc)["trust"] == 65


def test_concurrent_distinct_deliveries_and_context_keep_memory_and_trust_in_sync(session, example):
    recipient = "seonwoo"
    sender = "haewon"
    first = transfer(example["approvedEvent"], 1, sender, recipient)
    distinct = transfer(first, 1, sender, recipient, fragmentId="distinct-fragment")
    distinct.update(eventId="share-same-sequence", requestId="request-share-same-sequence")
    source = first["payload"]["originSourceRef"]
    gate = Barrier(3)

    def apply(event):
        gate.wait()
        try:
            return session.apply_game_event(event, relationship_signals=[helpful(event)])
        except ContractError as error:
            assert error.code == "STALE_STATE"
            return False

    def view():
        gate.wait()
        return session.context(identity(recipient)["principal"], interview_for(example, recipient))

    with ThreadPoolExecutor(max_workers=3) as executor:
        results = [executor.submit(apply, event) for event in (first, distinct)]
        reader = executor.submit(view)
        frame = reader.result()
        assert sum(result.result() for result in results) == 1
    received = [row for row in frame["memories"] if row["originSourceRef"] == source]
    trust = next(row["trust"] for row in frame["relationships"] if row["toActorId"] == sender)
    assert (len(received), trust) in {(0, 61), (1, 65)}
    [accepted] = memories(session, recipient, source_ref=source)
    rejected = distinct if accepted["receivedEventId"] == first["eventId"] else first
    ordered = {
        **rejected,
        "eventId": "share-next",
        "requestId": "request-share-next",
        "sequence": 2,
    }
    assert session.apply_game_event(ordered, relationship_signals=[helpful(ordered)])
    assert len(memories(session, recipient, source_ref=source)) == 2
    assert relationship(session, recipient, sender)["trust"] == 69


def test_restore_selects_saved_seed_and_rules_among_two_versions(session, example, monkeypatch):
    first = example["approvedEvent"]
    assert session.apply_game_event(first, relationship_signals=[helpful(first)])
    saved = json.loads(json.dumps(session.snapshot()))

    seed_v1 = state_module._RELATIONSHIP_SEEDS[1]
    policy_v1 = relationship_module._POLICIES[1]
    pair = ("seonwoo", "haewon")
    helpful_kind = RelationshipSignalKind.HELPFUL_SHARE
    monkeypatch.setattr(
        state_module,
        "_RELATIONSHIP_SEEDS",
        {1: seed_v1, 2: {**seed_v1, pair: replace(seed_v1[pair], trust=20)}},
    )
    monkeypatch.setattr(
        relationship_module,
        "_POLICIES",
        {1: policy_v1, 2: {**policy_v1, helpful_kind: replace(policy_v1[helpful_kind], amount=13)}},
    )
    changed = NpcSession(
        SESSION_ID, CASE_VERSION, relationship_seed_version=2, relationship_policy_version=2
    )
    assert changed.apply_game_event(first, relationship_signals=[helpful(first)])
    assert relationship(changed, *pair)["trust"] == 33
    restored = NpcSession.restore(saved, session_id=SESSION_ID, case_version=CASE_VERSION)
    assert restored.snapshot() == saved
    assert relationship(restored, *pair)["trust"] == 65
    assert not restored.apply_game_event(first, relationship_signals=[helpful(first)])
    new = transfer(first, 11, pair[1], pair[0], fragmentId="different-fragment")
    assert restored.apply_game_event(new, relationship_signals=[helpful(new)])
    assert relationship(restored, *pair)["trust"] == 69


def test_e04_followup_double_separates_memory_from_relationship_effects(contracts, example):
    event = example["approvedEvent"]
    npc = "seonwoo"
    principal = identity(npc)["principal"]
    interview = interview_for(example, npc)
    focus = event["payload"]["originSourceRef"]

    def choose(context):
        sources = {row["toActorId"]: row["trust"] for row in context["relationships"]}
        matching = [
            row
            for row in context["memories"]
            if row["kind"] == "transmitted" and row["originSourceRef"] == focus
        ]
        if not matching:
            return "withhold"
        return (
            "verify_source" if sources[matching[0]["sourceActorId"]] >= 64 else "seek_corroboration"
        )

    observed = {}
    for name in ("neither", "memory", "relationship", "both"):
        session = NpcSession(SESSION_ID, CASE_VERSION, contracts=contracts)
        if name in {"memory", "both"}:
            signals = [helpful(event)] if name == "both" else []
            assert session.apply_game_event(event, relationship_signals=signals)
        elif name == "relationship":
            unrelated = transfer(
                event, 10, "haewon", npc, originSourceRef={"type": "statement", "id": "other"}
            )
            assert session.apply_game_event(unrelated, relationship_signals=[helpful(unrelated)])
        frame = session.context(principal, interview)
        assert frame["interview"] == interview
        observed[name] = choose(frame)
    assert observed == {
        "neither": "withhold",
        "memory": "seek_corroboration",
        "relationship": "withhold",
        "both": "verify_source",
    }
