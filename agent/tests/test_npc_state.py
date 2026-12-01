import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

import pytest

from agent.app.npc.contracts import CONTRACTS, ContractError, Contracts, NpcPrincipal
from agent.app.npc.state import NpcSession

SESSION_ID = "joint-demo"
CASE_VERSION = "case-01-draft-1"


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


def observation(event, npc_id="dohyeon", **overrides):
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


def present(session, sequence, evidence_id, *, npc_id="dohyeon", finding=None):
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
        ("dohyeon", "강도현", "argument-caused-death"),
        ("seoyun", "한서윤", "impostor-suspicion"),
        ("harin", "윤하린", "fear-of-abandonment"),
        ("jaehyeon", "이재현", "argument-caused-death"),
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
    session.apply_game_event(event, [observation(event, "harin", visibility={"kind": "public"})])
    own = memories(session, "harin")[-1]
    caller = identity("seoyun")
    with pytest.raises(ContractError, match="권한") as error:
        session.decision_state(**{**caller, "npc_id": "harin"})
    assert error.value.code == "FORBIDDEN"
    with pytest.raises(ContractError) as error:
        session.query_memories(**{**caller, "npc_id": "harin"})
    assert error.value.code == "FORBIDDEN"
    with pytest.raises(ContractError) as error:
        session.memory_details(**caller, memory_id=own["memoryId"])
    assert error.value.code == "FORBIDDEN"
    assert own not in memories(session, "seoyun")
    assert "secret-harin" not in json.dumps(decision(session, "seoyun"), ensure_ascii=False)


def test_authentication_is_bound_to_session_and_known_npc(session):
    for principal, session_id, npc_id, code in [
        (NpcPrincipal("other", "harin"), SESSION_ID, "harin", "SESSION_MISMATCH"),
        (NpcPrincipal(SESSION_ID, "harin"), "other", "harin", "SESSION_MISMATCH"),
        (NpcPrincipal(SESSION_ID, "unknown"), SESSION_ID, "unknown", "FORBIDDEN"),
    ]:
        with pytest.raises(ContractError) as error:
            session.query_memories(principal, session_id=session_id, npc_id=npc_id)
        assert error.value.code == code


def test_conversation_is_captured_from_the_approved_player_action(session):
    text = "제가 보호 범위를 지키겠습니다."
    event = player_event(1, {"type": "promise", "npcId": "harin", "text": text})
    baseline = NpcSession("new-session", CASE_VERSION)
    assert session.apply_game_event(event)
    assert not session.apply_game_event(event)
    [row] = memories(session, "harin", source_ref={"type": "event", "id": "ev-1"})
    assert (row["summary"], row["kind"], row["direct"], row["sourceActorId"]) == (
        text,
        "conversation",
        True,
        "investigator",
    )
    assert not memories(session, "jaehyeon", source_ref=row["originSourceRef"])
    assert not baseline.query_memories(
        NpcPrincipal("new-session", "harin"),
        session_id="new-session",
        npc_id="harin",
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
    [memory] = memories(session, "dohyeon", kind="direct", min_importance=80)
    details = session.memory_details(**identity("dohyeon"), memory_id=memory["memoryId"])
    assert details == {
        "memory": memory,
        "importance": 85,
        "fragmentId": "observation",
        "sequence": 4,
        "recordedAt": event["recordedAt"],
    }
    assert memory["sourceActorId"] == "dohyeon"
    assert memory["gameMinute"] == 844 and memory["receivedEventId"] == "ev-4"
    assert memory["direct"] is True
    assert [row["direct"] for row in memories(session, "dohyeon", kind="inference")] == [False]
    [row] = memories(session, "dohyeon", kind="action_result", min_importance=70)
    assert row["direct"] is True


def test_approved_share_reuses_the_contract_and_keeps_origin_and_sender(session, example):
    shared = example["approvedEvent"]
    source_ref = shared["payload"]["originSourceRef"]
    assert not memories(session, "jaehyeon", source_ref=source_ref)
    assert session.apply_game_event(shared)
    [received] = memories(session, "jaehyeon", kind="transmitted", source_ref=source_ref)
    assert received["receivedEventId"] == shared["eventId"]
    assert received["sourceActorId"] == "harin"
    assert received["direct"] is False
    assert received["gameMinute"] == 861
    assert received["visibility"] == {"kind": "npc", "npcIds": ["jaehyeon"]}
    assert not memories(session, "harin", source_ref=source_ref)
    assert not memories(session, "dohyeon", source_ref=source_ref)
    assert all(row["direct"] for row in memories(session, "jaehyeon", kind="direct"))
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
    retransmission["payload"]["senderNpcId"] = "seoyun"
    assert not session.apply_game_event(retransmission)
    assert session.snapshot()["lastSequence"] == 11

    other_fragment = deepcopy(retransmission)
    other_fragment.update(eventId="new-fragment", sequence=12)
    other_fragment["payload"]["fragmentId"] = "e04-caller-confirmation"
    assert session.apply_game_event(other_fragment)
    source = event["payload"]["originSourceRef"]
    assert len(memories(session, "jaehyeon", source_ref=source)) == 2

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
        ({"kind": "npc", "npcIds": ["harin"]}, {"type": "evidence", "id": "E04"}, "FORBIDDEN"),
        (
            {"kind": "npc", "npcIds": ["jaehyeon"]},
            {"type": "case_record", "id": "truth"},
            "FORBIDDEN",
        ),
        (
            {"kind": "npc", "npcIds": ["jaehyeon"]},
            {"type": "memory", "id": "initial-harin-last-encounter"},
            "FORBIDDEN",
        ),
        (
            {"kind": "npc", "npcIds": ["jaehyeon"]},
            {"type": "memory", "id": "secret-harin-current-responsibility"},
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
    forged = observation(event, "jaehyeon", kind="transmitted", sourceActorId="harin")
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
    initial = memories(session, "dohyeon")
    good = observation(event, fragmentId="good")
    bad = observation(event, fragmentId="bad", **override)
    with pytest.raises(ContractError) as error:
        session.apply_game_event(event, [good, bad])
    assert error.value.code == code
    assert memories(session, "dohyeon") == initial
    assert session.snapshot()["lastSequence"] == 0
    assert session.apply_game_event(event, [good])


def test_target_and_refutation_must_match_approved_evidence(session):
    event = player_event(1, {"type": "present_evidence", "npcId": "harin", "evidenceId": "E12"})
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
    before = beliefs(session, "dohyeon")[key]
    others_before = beliefs(session, "jaehyeon")
    present(session, 1, "E04")
    present(session, 2, "E12")  # An authorized view may omit the actual finding.
    assert beliefs(session, "dohyeon")[key] == before
    finding = {"E05": "clinic-alibi-confirmed", "E12": "earlier-injury-ruled-out"}
    present(session, 3, order[0], finding=finding[order[0]])
    assert beliefs(session, "dohyeon")[key] == before
    event, row = present(session, 4, order[1], finding=finding[order[1]])
    assert not session.apply_game_event(event, [row])
    updated = beliefs(session, "dohyeon")[key]
    assert updated["status"] == "revised" and updated["summary"] != before["summary"]
    basis = {
        session.memory_details(**identity("dohyeon"), memory_id=ref["id"])["memory"][
            "receivedEventId"
        ]
        for ref in updated["basisRefs"]
    }
    assert basis == {"ev-3", "ev-4"}
    assert beliefs(session, "jaehyeon") == others_before
    assert decision(session, "dohyeon")["profile"]["secrets"]


def test_mere_rumor_cannot_revise_a_belief(session, example):
    event = example["approvedEvent"]
    event["payload"]["originSourceRef"]["id"] = "E12"
    initial = beliefs(session, "jaehyeon")
    session.apply_game_event(event)
    assert beliefs(session, "jaehyeon") == initial
    present(session, 11, "E12", npc_id="jaehyeon", finding="earlier-injury-ruled-out")
    assert beliefs(session, "jaehyeon")["argument-caused-death"]["status"] == "revised"


def test_partial_e09_needs_certified_survival_and_does_not_disclose_current_identity(session):
    present(session, 1, "E06", npc_id="seoyun", finding="victim-identity-confirmed")
    present(session, 2, "E07", npc_id="seoyun", finding="past-verdict-record-confirmed")
    present(session, 3, "E09", npc_id="seoyun")
    assert beliefs(session, "seoyun")["impostor-suspicion"]["status"] == "revised"
    assert beliefs(session, "seoyun")["past-verdict-doubt"]["status"] == "held"
    present(session, 4, "E09", npc_id="seoyun", finding="past-survival-confirmed")
    assert beliefs(session, "seoyun")["past-verdict-doubt"]["status"] == "revised"
    assert "실제 한지우" not in json.dumps(decision(session, "seoyun"), ensure_ascii=False)


def test_contract_context_uses_owned_state_and_authorized_external_fields(session, example):
    interview = example["interview"]
    seeds = example["seed"]["npcs"]["harin"]
    principal = NpcPrincipal(SESSION_ID, "harin")
    candidate = seeds["shareCandidates"][0]
    context = session.context(
        principal, interview, relationships=seeds["relationships"], share_candidates=[candidate]
    )
    assert context["profile"]["npcId"] == "harin"
    assert "secrets" not in context["profile"]
    assert all(row["ownerNpcId"] == "harin" for row in context["memories"])
    assert context["shareCandidates"] == [candidate]
    context["memories"].clear()
    assert memories(session, "harin")
    with pytest.raises(ContractError) as error:
        session.context(
            principal, interview, relationships=example["seed"]["npcs"]["jaehyeon"]["relationships"]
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
    restored = NpcSession.restore(wire, session_id=SESSION_ID, case_version=CASE_VERSION)
    assert restored.snapshot() == wire
    for npc_id in ("harin", "jaehyeon", "dohyeon", "seoyun"):
        assert decision(restored, npc_id) == decision(session, npc_id)
        assert memories(restored, npc_id) == memories(session, npc_id)
    assert not restored.apply_game_event(event, [row])
    assert not restored.apply_game_event(shared)
    resent = deepcopy(shared)
    resent.update(eventId="late-transfer", sequence=13)
    assert not restored.apply_game_event(resent)
    assert restored.snapshot()["lastSequence"] == 13
    assert session.snapshot()["lastSequence"] == 12


def test_restore_checks_version_session_content_and_sequence(session, example):
    session.apply_game_event(example["approvedEvent"])
    wire = session.snapshot()
    for override, code in [
        ({"sessionId": "other"}, "SESSION_MISMATCH"),
        ({"caseVersion": "other"}, "STALE_STATE"),
        ({"caseId": "other"}, "STALE_STATE"),
        ({"snapshotVersion": 2}, "INVALID_REQUEST"),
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
    value = decision(session, "harin")
    value["profile"]["secrets"].clear()
    value["initialKnowledge"].clear()
    value["beliefs"][0]["status"] = "revised"
    fresh = NpcSession("fresh", CASE_VERSION)
    assert fresh.decision_state(
        NpcPrincipal("fresh", "harin"), session_id="fresh", npc_id="harin"
    ) == decision(session, "harin")
    assert decision(session, "harin")["profile"]["secrets"]
    assert beliefs(session, "harin")["fear-of-abandonment"]["status"] == "held"


def test_approved_transfer_appears_in_next_contract_context(session, example):
    principal = NpcPrincipal(SESSION_ID, "jaehyeon")
    interview = {
        **example["interview"],
        "npcId": "jaehyeon",
        "gameMinute": 862,
        "action": {"type": "question", "npcId": "jaehyeon", "text": "자백 시각을 어떻게 보세요?"},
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
    assert memory["kind"] == "transmitted" and memory["sourceActorId"] == "harin"
