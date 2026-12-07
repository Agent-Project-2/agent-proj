import asyncio
import json
from copy import deepcopy

import pytest
from pydantic_ai.models.function import FunctionModel

from agent.app.npc.action_contract_mock import ActionContractMock
from agent.app.npc.contract_mock import NpcContractMock
from agent.app.npc.contracts import CONTRACTS, ContractError, Contracts, NpcPrincipal
from agent.app.npc.host_contract_mock import NpcHostContractMock
from agent.app.npc.state import NpcSession
from agent.app.skills.runtime import GameSkills

INVESTIGATOR = "investigator"
HTTP_PRESENT = "action:present_evidence"
MCP_PRESENT = "tool:present_evidence"


def example(name):
    return json.loads((CONTRACTS / f"examples/{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def wire():
    return example("host-protocol")


@pytest.fixture
def action_host(wire):
    return ActionContractMock(wire["action"]["sessionId"])


def wire_round_trip(value):
    return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))


def test_initialization_example_and_main_snapshot_round_trip():
    contracts = Contracts()
    document = example("session-initialization")
    for row in (document, document["versionMismatch"]):
        contracts.validate("agent", "NpcInitializationRequest", wire_round_trip(row["request"]))
        contracts.validate("agent", "NpcInitializationResponse", wire_round_trip(row["response"]))

    seed = example("case-01-npc")["seed"]
    request = document["request"]
    assert (request["caseId"], request["caseVersion"]) == (seed["caseId"], seed["caseVersion"])
    host = NpcHostContractMock(seed["caseVersion"], set())
    acknowledgment = host.initialize(request)
    assert acknowledgment == document["response"]
    assert host.confirms_initialization(request, acknowledgment)
    for field in ("sessionId", "caseId", "caseVersion"):
        assert not host.confirms_initialization(request, {**acknowledgment, field: "mismatch"})
    rejected = host.initialize(document["versionMismatch"]["request"])
    assert rejected == document["versionMismatch"]["response"]
    assert not host.confirms_initialization(request, rejected)
    assert host.initialize({**request, "caseId": "other"}) == rejected
    assert host.initialize(request) == acknowledgment

    checkpoint = host.checkpoint(request["sessionId"])
    assert checkpoint["afterSequence"] == 0
    snapshot = wire_round_trip(checkpoint["snapshot"])
    assert snapshot["snapshotVersion"] == 2
    assert (
        NpcSession.restore(
            snapshot, session_id=request["sessionId"], case_version=seed["caseVersion"]
        ).snapshot()
        == snapshot
    )
    with pytest.raises(ContractError) as error:
        NpcSession.restore(
            {**snapshot, "caseVersion": "case-01-previous"},
            session_id=request["sessionId"],
            case_version=seed["caseVersion"],
        )
    assert error.value.code == "STALE_STATE"
    with pytest.raises(ContractError) as error:
        NpcSession.restore(snapshot, session_id="other", case_version=seed["caseVersion"])
    assert error.value.code == "SESSION_MISMATCH"

    format_1 = {
        field: snapshot[field]
        for field in ("sessionId", "caseId", "caseVersion", "lastSequence", "entries")
    }
    assert (
        NpcSession.restore(
            {**format_1, "snapshotVersion": 1},
            session_id=request["sessionId"],
            case_version=seed["caseVersion"],
        ).snapshot()
        == snapshot
    )
    old_format_1 = {**format_1, "snapshotVersion": 1, "caseVersion": "case-01-previous"}
    with pytest.raises(ContractError) as error:
        NpcSession.restore(
            old_format_1, session_id=request["sessionId"], case_version=seed["caseVersion"]
        )
    assert error.value.code == "STALE_STATE"


@pytest.mark.parametrize("value", [None, 2, "1", 1.0, True])
def test_versioned_mcp_result_rejects_other_versions(wire, value):
    result = wire["lookup"]["results"][0]
    with pytest.raises(ContractError, match="계약 버전"):
        Contracts().validate("mcp", "VersionedResult", {**result, "contractVersion": value})
    result.pop("contractVersion")
    with pytest.raises(ContractError, match="계약 버전"):
        Contracts().validate("mcp", "VersionedResult", result)


def test_mcp_lookup_matches_wire_and_keeps_failure_distinct(wire):
    contracts = Contracts()
    contracts.validate("mcp", "Call", wire["lookup"]["call"])
    write = wire["action"]
    contracts.validate(
        "mcp",
        "Call",
        {
            "name": "present_evidence",
            "arguments": {
                **{key: write[key] for key in ("sessionId", "requestId", "expectedStateVersion")},
                **{key: write["action"][key] for key in ("npcId", "evidenceId")},
            },
        },
    )
    for result in wire["lookup"]["results"]:
        contracts.validate("mcp", "VersionedResult", wire_round_trip(result))
    for failure in wire["failures"]:
        contracts.validate("game", "VersionedActionResult", wire_round_trip(failure))
        with pytest.raises(ContractError):
            contracts.validate("mcp", "ReceiptLookup", {"status": "found", "receipt": failure})
        with pytest.raises(ContractError):
            contracts.validate(
                "game",
                "VersionedActionResult",
                {key: val for key, val in failure.items() if key != "application"},
            )
    with pytest.raises(ContractError):
        contracts.validate(
            "mcp", "VersionedResult", {**wire["lookup"]["results"][0], "private": "x"}
        )
    with pytest.raises(ContractError):
        contracts.validate("mcp", "ReceiptLookup", {"status": "pending", "receipt": None})


def test_permission_and_error_precedence_matches_public_projections(action_host, wire):
    submitted = wire["action"]
    stale_foreign = {**submitted, "sessionId": "wrong", "expectedStateVersion": 10}
    malformed = {**stale_foreign, "extra": "not-allowed"}
    assert action_host.submit("npc-other", malformed, operation=HTTP_PRESENT)["error"]["code"] == (
        "INVALID_REQUEST"
    )
    assert action_host.submit("npc-other", stale_foreign, operation=HTTP_PRESENT)["error"][
        "code"
    ] == ("SESSION_MISMATCH")
    assert (
        action_host.submit("npc-other", submitted, operation=HTTP_PRESENT)
        == (wire["rejections"][0])
    )

    def present(npc_id, evidence_id, request_id, **fields):
        return action_host.submit(
            INVESTIGATOR,
            {
                **submitted,
                **fields,
                "requestId": request_id,
                "action": {**submitted["action"], "npcId": npc_id, "evidenceId": evidence_id},
            },
            operation=HTTP_PRESENT,
        )

    assert present("not-in-list", "E01", "r-id")["error"]["code"] == "INVALID_REQUEST"
    withheld = present("npc-away", "E09", "r-unacquired")
    nonexistent = present("npc-away", "E99", "r-unacquired")
    assert withheld["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"
    assert nonexistent["error"]["code"] == "REQUEST_CONFLICT"
    assert present("npc-away", "E99", "r-nonexistent")["error"] == withheld["error"]
    assert present("npc-away", "E01", "r-location")["error"]["code"] == "NOT_HERE"

    def inspect(object_id, *, expected=0):
        return action_host.submit(
            INVESTIGATOR,
            {
                **submitted,
                "requestId": f"r-{object_id}",
                "expectedStateVersion": expected,
                "action": {"type": "inspect", "objectId": object_id},
            },
            operation="action:inspect",
        )["error"]

    assert inspect("private-object") == inspect("unknown-object")
    assert inspect("private-object")["code"] == "UNAVAILABLE"
    assert inspect("distant-object")["code"] == "NOT_HERE"
    assert inspect("another-hidden-object", expected=2)["code"] == "STALE_STATE"
    assert not action_host.applied_event_ids


def test_stale_id_and_initial_operation_are_sticky(action_host, wire):
    submitted = wire["action"]
    action_host.state_version = 1
    stale = action_host.submit(INVESTIGATOR, submitted, operation=HTTP_PRESENT)
    assert stale == wire["rejections"][1]
    assert action_host.submit(INVESTIGATOR, submitted, operation=HTTP_PRESENT) == {
        **stale,
        "replayed": True,
    }
    updated = {**submitted, "expectedStateVersion": 1}
    for modified, operation in ((updated, HTTP_PRESENT), (submitted, MCP_PRESENT)):
        assert action_host.submit(INVESTIGATOR, modified, operation=operation)["error"]["code"] == (
            "REQUEST_CONFLICT"
        )
    new = {**updated, "requestId": "r-refresh"}
    accepted = action_host.submit(INVESTIGATOR, new, operation=MCP_PRESENT)
    padded = {**new, "action": {**new["action"], "evidenceId": " E01 "}}
    assert action_host.submit(INVESTIGATOR, padded, operation=MCP_PRESENT) == {
        **accepted,
        "replayed": True,
    }
    action_host.may_invoke = False
    forbidden = action_host.submit(INVESTIGATOR, new, operation=MCP_PRESENT)
    assert forbidden["error"]["code"] == "FORBIDDEN"
    assert "eventId" not in forbidden
    assert action_host.applied_event_ids == [accepted["eventId"]]
    assert action_host.state_version == 2


def test_not_sent_can_reuse_id_but_unknown_is_resolved_by_lookup(action_host, wire):
    submitted = wire["action"]
    call = wire["lookup"]["call"]
    retry = action_host.submit(INVESTIGATOR, submitted, operation=HTTP_PRESENT, not_sent=True)
    assert retry == wire["failures"][0]
    assert action_host.lookup(INVESTIGATOR, call) == wire["lookup"]["results"][3]

    worker = object()
    assert (
        action_host.submit(INVESTIGATOR, submitted, operation=HTTP_PRESENT, worker=worker)
        == (wire["failures"][1])
    )
    assert (
        action_host.submit(INVESTIGATOR, submitted, operation=HTTP_PRESENT) == wire["failures"][1]
    )
    assert action_host.submit(INVESTIGATOR, submitted, operation=MCP_PRESENT)["error"]["code"] == (
        "REQUEST_CONFLICT"
    )
    assert action_host.lookup(INVESTIGATOR, call) == wire["lookup"]["results"][1]
    assert action_host.lookup(INVESTIGATOR, call, readable=False) == wire["lookup"]["results"][3]
    assert action_host.lookup("npc-witness", call) == wire["lookup"]["results"][3]

    result = action_host.complete(INVESTIGATOR, submitted["requestId"], now=4.999, worker=worker)
    assert action_host.lookup(INVESTIGATOR, call)["outcome"]["value"] == {
        "status": "found",
        "receipt": result,
    }
    action_host.may_lookup = False
    assert action_host.lookup(INVESTIGATOR, call)["outcome"] == {
        "kind": "error",
        "error": wire["rejections"][0]["error"],
    }
    assert action_host.applied_event_ids == [result["eventId"]]


def test_timeout_and_explicit_finalization_block_late_workers(action_host, wire):
    submitted = wire["action"]
    request_id = submitted["requestId"]
    call = wire["lookup"]["call"]
    worker = object()
    action_host.submit(INVESTIGATOR, submitted, operation=MCP_PRESENT, now=20, worker=worker)
    assert (
        action_host.complete(INVESTIGATOR, request_id, now=25, worker=worker) == wire["failures"][0]
    )
    assert action_host.lookup(INVESTIGATOR, call) == wire["lookup"]["results"][3]

    next_worker = object()
    action_host.submit(INVESTIGATOR, submitted, operation=MCP_PRESENT, now=26, worker=next_worker)
    assert action_host.complete(INVESTIGATOR, request_id, now=27, worker=worker) is None
    assert not action_host.finalize_not_applied(INVESTIGATOR, request_id, now=55.999)
    assert action_host.lookup(INVESTIGATOR, call) == wire["lookup"]["results"][1]
    assert action_host.lookup(INVESTIGATOR, call) == wire["lookup"]["results"][1]
    assert action_host.finalize_not_applied(INVESTIGATOR, request_id, now=56)
    assert action_host.lookup(INVESTIGATOR, call) == wire["lookup"]["results"][2]
    assert action_host.complete(INVESTIGATOR, request_id, now=57, worker=next_worker) is None
    write = action_host.submit(INVESTIGATOR, submitted, operation=MCP_PRESENT)
    assert write == wire["failures"][1]
    contracts = action_host.contracts
    for definition in ("ActionResult", "VersionedActionResult"):
        contracts.validate("game", definition, wire_round_trip(write))
    lookup = action_host.lookup(INVESTIGATOR, call)
    assert lookup == wire["lookup"]["results"][2]
    contracts.validate("mcp", "VersionedResult", wire_round_trip(lookup))
    assert action_host.complete(INVESTIGATOR, request_id, now=58, worker=next_worker) is None
    assert not action_host.applied_event_ids and action_host.state_version == 0


@pytest.mark.parametrize(
    ("changed", "value", "code"),
    [
        ("state_version", 2, "STALE_STATE"),
        ("may_write", False, "FORBIDDEN"),
        ("place", "clinic", "NOT_HERE"),
    ],
)
def test_apply_time_revalidation_does_not_disclose_private_reason(
    action_host, wire, changed, value, code
):
    worker = object()
    submitted = wire["action"]
    action_host.submit(INVESTIGATOR, submitted, operation=HTTP_PRESENT, worker=worker)
    setattr(action_host, changed, value)
    receipt = action_host.complete(INVESTIGATOR, submitted["requestId"], now=1, worker=worker)
    assert receipt["error"]["code"] == code
    assert action_host.lookup(INVESTIGATOR, wire["lookup"]["call"])["outcome"]["value"] == {
        "status": "found",
        "receipt": receipt,
    }
    assert not action_host.applied_event_ids


def test_display_kind_is_public_projection_of_existing_agent_proposal(wire):
    contracts = Contracts()
    case = example("case-01-npc")
    seed, interview = case["seed"], case["interview"]
    npc = NpcPrincipal(seed["sessionId"], interview["npcId"])
    mock = NpcContractMock(seed, contracts=contracts)
    dialogue, testimony, notice = wire["interviewDisplay"]
    for row in (dialogue, testimony, notice):
        contracts.validate("game", "InterviewDisplay", wire_round_trip(row))
        contracts.validate("game", "ActionResult", {"status": "accepted", **row})
    fallback = mock.respond(npc, interview, available=False)
    assert fallback["status"] == "fallback"
    assert fallback["utterance"] == notice["message"]
    assert not fallback["basisRefs"]
    assert "displayKind" not in fallback  # B projects this after validation.
    for row in (
        {"displayKind": "testimony", "message": testimony["message"]},
        {**dialogue, "statementId": "stmt-caller"},
        {**notice, "basisRefs": []},
    ):
        with pytest.raises(ContractError):
            contracts.validate("game", "InterviewDisplay", row)
    with pytest.raises(ContractError):
        contracts.validate(
            "game", "ActionResult", {"status": "accepted", **notice, "evidenceId": "E09"}
        )
    with pytest.raises(ContractError):
        contracts.validate(
            "game", "ActionResult", {"status": "accepted", **notice, "eventId": "ev-1"}
        )


def test_versioned_public_session_projects_only_public_event_summaries(wire):
    contracts = Contracts()
    path = CONTRACTS.parent / "game/examples/session-new.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    legacy = {key: val for key, val in document["response"].items() if key != "contractVersion"}
    state = {**legacy, "contractVersion": 1, "events": [wire["publicEvent"]]}
    contracts.validate("game", "VersionedPublicSession", wire_round_trip(state))
    with pytest.raises(ContractError, match="계약 버전"):
        contracts.validate("game", "VersionedPublicSession", legacy)
    with pytest.raises(ContractError):
        contracts.validate("game", "VersionedPublicSession", {**state, "events": [wire["event"]]})


def test_four_ending_results_and_basic_reaction_fallback_round_trip():
    contracts = Contracts()
    rows = [row for row in example("deduction") if "verdictId" in row["expected"]]
    assert {row["expected"]["ending"] for row in rows} == {"true", "normal", "bad", "incomplete"}
    for row in rows:
        verdict = row["expected"]
        for outcome in (verdict, {**verdict, "reactionStatus": "fallback"}):
            response = {
                "status": "accepted",
                "requestId": row["request"]["requestId"],
                "verdict": outcome,
            }
            contracts.validate("game", "VersionedActionResult", wire_round_trip(response))
            assert outcome["verdictId"] == verdict["verdictId"]


def test_private_host_event_is_rejected_before_skill_load(wire):
    contracts = Contracts()
    case = example("case-01-npc")
    seed, interview = case["seed"], case["interview"]
    npc = NpcPrincipal(seed["sessionId"], interview["npcId"])
    context = NpcContractMock(seed, contracts=contracts).context(npc, interview)
    event = {
        **wire["event"],
        "sessionId": seed["sessionId"],
        "requestId": interview["requestId"],
        "payload": {"action": interview["action"]},
        "visibility": {"kind": "server"},
    }

    def unexpected_model_call(*_):
        pytest.fail("The private event must be rejected before model access.")

    skills = GameSkills(FunctionModel(unexpected_model_call), contracts=contracts)
    with pytest.raises(ContractError) as error:
        asyncio.run(skills.autonomy(npc, context, event))
    assert error.value.code == "FORBIDDEN"


def test_game_event_payloads_and_public_summary_are_separate(wire):
    contracts = Contracts()
    base = wire["event"]
    shared = example("case-01-npc")["approvedEvent"]["payload"]
    payloads = {
        "player_action_applied": base["payload"],
        "npc_action_applied": {
            "npcId": "npc-witness",
            "action": {"type": "move", "locationId": "square"},
        },
        "evidence_acquired": {
            "evidenceId": "E01",
            "acquisition": {
                "eventId": base["eventId"],
                "sourceId": "dispatch",
                "locationId": "square",
                "gameMinute": 840,
                "method": "dispatch",
            },
        },
        "statement_published": {
            "statementId": "stmt-1",
            "speakerNpcId": "npc-witness",
            "eventId": base["eventId"],
            "text": "확인된 기록입니다.",
            "gameMinute": 840,
            "basisRefs": [],
            "correctsStatementId": None,
            "visibility": {"kind": "public"},
        },
        "deduction_decided": {"verdictId": "verdict-1"},
        "information_shared": shared,
    }
    for kind, payload in payloads.items():
        event = {**base, "type": kind, "payload": payload}
        if kind == "information_shared":
            event.update(
                actorId=shared["senderNpcId"],
                visibility=shared["visibility"],
                causationEventId="ev-a0a0a0a0a0a0",
            )
        contracts.validate_host_event(wire_round_trip(event))
        for field in payload:
            incomplete = {key: value for key, value in payload.items() if key != field}
            with pytest.raises(ContractError):
                contracts.validate_host_event({**event, "payload": incomplete})
    for extra in ("sequence", "actorId", "requestId", "causationEventId", "recordedAt", "payload"):
        with pytest.raises(ContractError):
            contracts.validate("game", "PublicEventSummary", {**wire["publicEvent"], extra: None})
    contracts.validate("game", "PublicEventSummary", wire_round_trip(wire["publicEvent"]))
    with pytest.raises(ContractError):
        contracts.validate(
            "game", "PublicEventSummary", {**wire["publicEvent"], "type": "information_shared"}
        )


def test_cursor_empty_page_advances_and_validates_its_bounds(wire):
    base = wire["event"]
    session_id = base["sessionId"]
    seed = example("case-01-npc")["seed"]
    host = NpcHostContractMock(seed["caseVersion"], {"npc-witness"})
    initialized = {
        "sessionId": session_id,
        "caseId": seed["caseId"],
        "caseVersion": seed["caseVersion"],
    }
    acknowledgment = host.initialize(initialized)
    journal = [
        {**base, "eventId": f"ev-{seq:012x}", "sequence": seq, "visibility": {"kind": "server"}}
        for seq in range(1, 13)
    ]
    row = wire["emptyPage"]
    first_page = host.cursor_page(session_id, {"afterSequence": 0}, journal[:10])
    first_point = host.consume_page(session_id, first_page)
    assert first_point["afterSequence"] == 10
    assert first_point["snapshot"]["lastSequence"] == 0
    empty = host.cursor_page(session_id, row["request"], journal)
    assert wire_round_trip(empty) == row["response"]
    with pytest.raises(ContractError):
        host.consume_page(session_id, {**empty, "hasMore": True})
    assert host.checkpoint(session_id) == first_point
    point = host.consume_page(session_id, empty)
    assert point["afterSequence"] == 12 and point["snapshot"] == first_point["snapshot"]
    assert host.initialize(initialized) == acknowledgment
    assert host.checkpoint(session_id) == point
    with pytest.raises(ContractError) as error:
        host.cursor_page(session_id, {"afterSequence": 13}, journal)
    assert error.value.code == "STALE_STATE"


def test_cursor_share_is_scoped_and_duplicate_snapshot_application_is_atomic(wire):
    case = example("case-01-npc")
    seed, previous = case["seed"], case["approvedEvent"]
    recipient = previous["payload"]["recipientNpcId"]
    session_id = seed["sessionId"]
    host = NpcHostContractMock(seed["caseVersion"], {recipient})
    host.initialize({key: seed[key] for key in ("sessionId", "caseId", "caseVersion")})
    event = {
        **previous,
        "eventId": "ev-000000000002",
        "causationEventId": "ev-a0a0a0a0a0a0",
        "sequence": 2,
        "recordedAt": wire["event"]["recordedAt"],
        "actorId": previous["payload"]["senderNpcId"],
        "locationId": "square",
        "visibility": previous["payload"]["visibility"],
        "summary": "승인 자료 전달",
    }
    public = {**wire["event"], "sessionId": session_id, "eventId": "ev-000000000001"}
    journal = [public, event]
    whole_page = host.cursor_page(session_id, {"afterSequence": 0}, journal)
    first_checkpoint = host.checkpoint(session_id)
    whole_page["events"][-1]["actorId"] = "imposter"
    with pytest.raises(ContractError, match="수신 기억"):
        host.consume_page(session_id, whole_page)
    assert host.checkpoint(session_id) == first_checkpoint

    first_page = host.cursor_page(session_id, {"afterSequence": 0, "limit": 1}, journal)
    assert first_page["hasMore"] and first_page["scannedThroughSequence"] == 1
    host.consume_page(session_id, first_page)
    page = host.cursor_page(session_id, {"afterSequence": 1, "limit": 1}, journal)
    assert page["lastDeliveredSequence"] == page["scannedThroughSequence"] == 2

    observer = NpcHostContractMock(seed["caseVersion"], {previous["payload"]["senderNpcId"]})
    assert not observer.cursor_page(session_id, {"afterSequence": 1}, journal)["events"]

    bad = deepcopy(page)
    bad["events"][0]["actorId"] = "imposter"
    before = host.checkpoint(session_id)
    with pytest.raises(ContractError) as error:
        host.consume_page(session_id, bad)
    assert error.value.code == "FORBIDDEN"
    assert before == host.checkpoint(session_id)
    point = host.consume_page(session_id, page)
    assert host.consume_page(session_id, page) == point
    conflict = deepcopy(page)
    conflict["events"][0]["payload"]["summary"] = "다른 내용"
    with pytest.raises(ContractError) as error:
        host.consume_page(session_id, conflict)
    assert error.value.code == "REQUEST_CONFLICT"
    assert host.checkpoint(session_id) == point

    restored = NpcSession.restore(
        wire_round_trip(point["snapshot"]), session_id=session_id, case_version=seed["caseVersion"]
    )
    received = restored.query_memories(
        NpcPrincipal(session_id, recipient), session_id=session_id, npc_id=recipient
    )
    assert len([row for row in received if row.get("receivedEventId") == event["eventId"]]) == 1
    assert restored.snapshot() == point["snapshot"]
