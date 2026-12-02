import json
from copy import deepcopy

import pytest
from jsonschema import Draft202012Validator

from agent.app.npc.contract_mock import (
    CONTRACTS,
    ContractError,
    Contracts,
    NpcContractMock,
    NpcPrincipal,
)


@pytest.fixture
def case():
    return json.loads((CONTRACTS / "examples/case-01-npc.json").read_text(encoding="utf-8"))


@pytest.fixture
def mock(case):
    return NpcContractMock(case["seed"])


def principal(npc_id="harin"):
    return NpcPrincipal("joint-demo", npc_id)


def read_memory(mock, actor, npc_id=None, session_id=None):
    return mock.call_read_tool(
        actor,
        {
            "name": "get_npc_memory",
            "arguments": {
                "sessionId": session_id or actor.session_id,
                "npcId": npc_id or actor.npc_id,
            },
        },
    )["outcome"]


def test_documents_and_deductions_validate():
    for path in (CONTRACTS / "schemas").glob("*.schema.json"):
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))
    contracts = Contracts()
    scenarios = json.loads((CONTRACTS / "examples/deduction.json").read_text(encoding="utf-8"))
    assert {row["expected"].get("ending") for row in scenarios} == {
        "true",
        "normal",
        "bad",
        "incomplete",
        None,
    }
    for row in scenarios:
        contracts.validate("game", "ActionRequest", row["request"])
        if "ending" in row["expected"]:
            verdict = row["expected"]
            contracts.validate("game", "Verdict", verdict)
            with pytest.raises(ContractError, match="공통 계약"):
                contracts.validate(
                    "game", "Verdict", {**verdict, "caseSolved": not verdict["caseSolved"]}
                )
        else:
            contracts.validate("game", "ActionResult", row["expected"])


def test_receipt_lookup_keeps_unconfirmed_distinct_from_approved(mock, case):
    event = case["approvedEvent"]
    receipt = {
        "status": "accepted",
        "requestId": event["requestId"],
        "eventId": event["eventId"],
        "replayed": True,
    }
    for value in (
        {"status": "found", "receipt": receipt},
        {"status": "pending"},
        {"status": "unconfirmed"},
        {"status": "not_applied"},
    ):
        mock.contracts.validate(
            "mcp",
            "Result",
            {"name": "get_action_result", "outcome": {"kind": "ok", "value": value}},
        )
    with pytest.raises(ContractError):
        mock.contracts.validate("mcp", "ReceiptLookup", {"status": "found"})


def test_share_proposal_does_not_deliver_until_game_approval(mock, case):
    event = case["approvedEvent"]
    decision = mock.respond(principal(), case["interview"])["decision"]
    call = mock.prepare_share(
        principal(),
        case["interview"],
        decision,
        request_id=event["requestId"],
        cause_id=event["causationEventId"],
    )
    assert call == case["expectedShare"]
    assert read_memory(mock, principal("jaehyeon")) == {"kind": "ok", "value": {"memories": []}}

    followup = {
        **case["interview"],
        "npcId": "jaehyeon",
        "locationId": "clinic",
        "requestId": "r-followup",
        "action": {"type": "question", "npcId": "jaehyeon", "text": "무엇부터 확인해야 하나요?"},
        "presentedEvidence": None,
    }
    before = mock.respond(principal("jaehyeon"), followup)
    assert mock.apply_approved_share(event)
    (memory,) = read_memory(mock, principal("jaehyeon"))["value"]["memories"]
    assert (memory["kind"], memory["direct"]) == ("transmitted", False)
    assert memory["sourceActorId"] == "harin"
    assert memory["originSourceRef"] == {"type": "evidence", "id": "E04"}
    assert memory["receivedEventId"] == event["eventId"]
    assert read_memory(mock, principal())["value"]["memories"] == []
    after = mock.respond(principal("jaehyeon"), followup)
    assert after["utterance"] != before["utterance"]
    assert not after["basisRefs"]
    assert memory["summary"] not in after["utterance"]


def test_replayed_and_relayed_event_do_not_duplicate_memory(mock, case):
    event = case["approvedEvent"]
    assert mock.apply_approved_share(event)
    assert not mock.apply_approved_share(deepcopy(event))

    other_sender = deepcopy(event)
    other_sender.update(eventId="ev-relay", requestId="r-relay", sequence=11)
    other_sender["payload"]["senderNpcId"] = "dohyeon"
    assert not mock.apply_approved_share(other_sender)
    assert len(read_memory(mock, principal("jaehyeon"))["value"]["memories"]) == 1

    mismatch = deepcopy(event)
    mismatch["payload"]["summary"] = "다른 내용"
    with pytest.raises(ContractError) as exc:
        mock.apply_approved_share(mismatch)
    assert exc.value.code == "REQUEST_CONFLICT"


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("pressure", 80, "pressure"),
        ("disclosureRisk", 80, "disclosure_risk"),
        ("relationships", [], "low_trust"),
    ],
)
def test_skill_withholds_under_risk_pressure_or_missing_trust(case, field, value, reason):
    case["seed"]["npcs"]["harin"][field] = value
    mock = NpcContractMock(case["seed"])
    decision = mock.respond(principal(), case["interview"])["decision"]
    assert decision == {"decision": "withhold", "reason": reason}
    assert (
        mock.prepare_share(
            principal(),
            case["interview"],
            decision,
            request_id="r-share",
            cause_id="ev-1",
        )
        is None
    )


def test_unavailable_skill_returns_fallback_without_disclosure(mock, case):
    reply = mock.respond(principal(), case["interview"], available=False)
    assert reply["status"] == "fallback"
    assert not reply["basisRefs"]
    assert reply["decision"] == {"decision": "withhold", "reason": "unavailable"}


def test_untrusted_candidate_cannot_be_forwarded(mock, case):
    decision = mock.respond(principal(), case["interview"])["decision"]
    decision["candidate"]["sourceRef"]["id"] = "E09"
    with pytest.raises(ContractError) as exc:
        mock.prepare_share(
            principal(),
            case["interview"],
            decision,
            request_id="r-share",
            cause_id="ev-1",
        )
    assert exc.value.code == "FORBIDDEN"


def test_private_memory_and_other_session_are_denied(mock, case):
    assert mock.apply_approved_share(case["approvedEvent"])
    assert read_memory(mock, principal(), npc_id="jaehyeon")["error"]["code"] == "FORBIDDEN"
    assert read_memory(mock, principal(), session_id="other")["error"]["code"] == "SESSION_MISMATCH"


def test_relationship_lookup_is_directional(mock):
    def trust(actor, target):
        outcome = mock.call_read_tool(
            principal(actor),
            {
                "name": "get_relationship",
                "arguments": {"sessionId": "joint-demo", "targetActorId": target},
            },
        )["outcome"]
        return outcome["value"]["relationship"]["trust"]

    assert trust("harin", "jaehyeon") == 84
    assert trust("jaehyeon", "harin") == 61


def test_cannot_spoof_tool_actor_or_attach_hidden_fields(mock, case):
    call = case["expectedShare"]
    call["arguments"]["senderNpcId"] = "dohyeon"
    with pytest.raises(ContractError, match="공통 계약"):
        mock.contracts.validate("mcp", "Call", call)
    interview = {**case["interview"], "caseTruth": "private"}
    with pytest.raises(ContractError, match="공통 계약"):
        mock.respond(principal(), interview)


@pytest.mark.parametrize("change", ["case", "actor", "document", "visibility", "session"])
def test_inconsistent_context_or_approval_cannot_add_memory(mock, case, change):
    interview = case["interview"]
    event = case["approvedEvent"]
    with pytest.raises(ContractError):
        if change == "case":
            mock.respond(principal(), {**interview, "caseId": "other"})
        elif change == "actor":
            mock.respond(principal("dohyeon"), interview)
        elif change == "document":
            interview["presentedEvidence"]["id"] = "E09"
            mock.respond(principal(), interview)
        elif change == "visibility":
            event["payload"]["visibility"]["npcIds"] = ["harin"]
            mock.apply_approved_share(event)
        else:
            mock.apply_approved_share({**event, "sessionId": "old-session"})
    assert read_memory(mock, principal("jaehyeon"))["value"]["memories"] == []
