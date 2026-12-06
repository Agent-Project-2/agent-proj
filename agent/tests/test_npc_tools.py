import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Lock

import pytest

from agent.app.mcp.npc_tools import NpcTools
from agent.app.npc.contracts import CONTRACTS, ContractError, Contracts, NpcPrincipal
from agent.app.npc.relationships import RelationshipSignalKind, VerifiedRelationshipSignal
from agent.app.npc.state import NpcSession

SESSION = "joint-demo"
CASE_VERSION = "case-01-draft-2"
SENDER = NpcPrincipal(SESSION, "haewon")
RECIPIENT = NpcPrincipal(SESSION, "seonwoo")
SOURCE = {"type": "evidence", "id": "E04"}


class ShareHost:
    """One fixture-backed game approval and an in-memory request ledger."""

    def __init__(self, example):
        self._event = deepcopy(example["approvedEvent"])
        self._args = deepcopy(example["expectedShare"]["arguments"])
        self._ledger = {}
        self._lock = Lock()
        self.events = []

    def candidates(self, principal, cause_id):
        if principal == SENDER and cause_id == self._args["causationEventId"]:
            return [deepcopy(self._args["candidate"])]
        return []

    def request(self, principal, args, may_share):
        request_id = args["requestId"]
        key = (principal.session_id, principal.npc_id, request_id)
        with self._lock:
            if key in self._ledger:
                original_args, receipt = self._ledger[key]
                if original_args != args:
                    return self._reject(request_id, "REQUEST_CONFLICT")
                if receipt["status"] == "accepted":
                    return {**receipt, "replayed": True}
                return deepcopy(receipt)
            if not may_share():
                receipt = self._reject(request_id, "FORBIDDEN")
            else:
                event = deepcopy(self._event)
                if self.events:
                    event["eventId"] += f"-{len(self.events)}"
                    event["sequence"] += len(self.events)
                event["requestId"] = request_id
                self.events.append(event)
                receipt = {
                    "status": "accepted",
                    "requestId": request_id,
                    "eventId": event["eventId"],
                    "replayed": False,
                }
            self._ledger[key] = deepcopy(args), deepcopy(receipt)
            return receipt

    @staticmethod
    def _reject(request_id, code):
        return {
            "status": "rejected",
            "requestId": request_id,
            "error": {"code": code, "message": "테스트 서버의 내부 파일과 조건"},
        }


@pytest.fixture(scope="module")
def contracts():
    return Contracts()


@pytest.fixture
def example():
    return json.loads((CONTRACTS / "examples/case-01-npc.json").read_text(encoding="utf-8"))


@pytest.fixture
def host(example):
    return ShareHost(example)


@pytest.fixture
def session(contracts):
    return NpcSession(SESSION, CASE_VERSION, contracts=contracts)


@pytest.fixture
def tools(session, host, contracts):
    return NpcTools(
        session, share_candidates=host.candidates, request_share=host.request, contracts=contracts
    )


def memory_call(principal, *, npc_id=None, session_id=None):
    return {
        "name": "get_npc_memory",
        "arguments": {
            "sessionId": session_id or principal.session_id,
            "npcId": npc_id or principal.npc_id,
        },
    }


def memories(tools, principal):
    return tools.call_npc_tool(principal, memory_call(principal))["outcome"]["value"]["memories"]


def relationship(tools, principal, target):
    call = {
        "name": "get_relationship",
        "arguments": {"sessionId": principal.session_id, "targetActorId": target},
    }
    return tools.call_npc_tool(principal, call)["outcome"]


def receipt(tools, principal, call):
    return tools.call_npc_tool(principal, call)["outcome"]["value"]


def helpful_share(event):
    return VerifiedRelationshipSignal(
        RECIPIENT.npc_id,
        SENDER.npc_id,
        RelationshipSignalKind.HELPFUL_SHARE,
        f"evidence/E04/{event['payload']['fragmentId']}",
    )


def test_memory_returns_owner_projection_and_no_secret_even_after_mutating_result(tools, session):
    before = session.snapshot()
    envelope = tools.call_npc_tool(SENDER, memory_call(SENDER))
    assert envelope["contractVersion"] == 1
    Contracts().validate("mcp", "VersionedResult", json.loads(json.dumps(envelope)))
    rows = memories(tools, SENDER)
    assert rows and all(row["ownerNpcId"] == SENDER.npc_id for row in rows)
    assert rows == session.query_memories(SENDER, session_id=SESSION, npc_id=SENDER.npc_id)
    serialized = json.dumps(rows, ensure_ascii=False)
    assert "secrets" not in serialized and "account-seonwoo" not in serialized
    assert all(
        row["originSourceRef"]["id"].startswith("account-haewon-")
        for row in rows
        if row["originSourceRef"]["type"] == "case_record"
    )
    for principal in (SENDER, RECIPIENT):
        profile = session.decision_state(principal, session_id=SESSION, npc_id=principal.npc_id)[
            "profile"
        ]
        assert all(secret["secretId"] not in serialized for secret in profile["secrets"])
    rows[0]["summary"] = "위조"
    assert memories(tools, SENDER)[0]["summary"] != "위조"
    assert session.snapshot() == before


def test_memory_returns_empty_list_when_owner_has_no_visible_records(contracts, host):
    class EmptyProjection(NpcSession):
        def query_memories(self, principal, *, session_id, npc_id):
            self.require_owner(principal, session_id, npc_id)
            return []

    tools = NpcTools(
        EmptyProjection(SESSION, CASE_VERSION, contracts=contracts),
        share_candidates=host.candidates,
        request_share=host.request,
        contracts=contracts,
    )
    assert memories(tools, SENDER) == []


@pytest.mark.parametrize(
    ("principal", "target", "session_id", "code"),
    [
        (SENDER, "seonwoo", SESSION, "FORBIDDEN"),
        (SENDER, "missing", SESSION, "FORBIDDEN"),
        (SENDER, "haewon", "other", "SESSION_MISMATCH"),
        (NpcPrincipal("other", "haewon"), "haewon", SESSION, "SESSION_MISMATCH"),
        (NpcPrincipal(SESSION, "investigator"), "haewon", SESSION, "FORBIDDEN"),
        (None, "haewon", SESSION, "FORBIDDEN"),
    ],
)
def test_memory_denies_other_owners_sessions_and_non_npcs(
    tools, principal, target, session_id, code
):
    call = memory_call(SENDER, npc_id=target, session_id=session_id)
    outcome = tools.call_npc_tool(principal, call)["outcome"]
    assert outcome["kind"] == "error"
    assert outcome["error"]["code"] == code
    assert target not in outcome["error"]["message"]


def test_relationship_returns_only_the_authenticated_direction(tools):
    forward = relationship(tools, SENDER, RECIPIENT.npc_id)["value"]["relationship"]
    reverse = relationship(tools, RECIPIENT, SENDER.npc_id)["value"]["relationship"]
    assert (forward["fromNpcId"], forward["toActorId"], forward["trust"]) == (
        "haewon",
        "seonwoo",
        84,
    )
    assert (reverse["fromNpcId"], reverse["toActorId"], reverse["trust"]) == (
        "seonwoo",
        "haewon",
        61,
    )
    assert relationship(tools, SENDER, "missing")["error"]["code"] == "FORBIDDEN"
    assert relationship(tools, NpcPrincipal("other", "haewon"), "seonwoo")["error"]["code"] == (
        "SESSION_MISMATCH"
    )
    spoof = {
        "name": "get_relationship",
        "arguments": {"sessionId": SESSION, "targetActorId": "haewon", "fromNpcId": "seonwoo"},
    }
    assert tools.call_npc_tool(SENDER, spoof)["outcome"]["error"]["code"] == "INVALID_REQUEST"


@pytest.mark.parametrize(
    "unexpected",
    [
        {"senderNpcId": "seonwoo"},
        {"summary": "모델이 작성한 문장"},
        {"visibility": {"kind": "public"}},
        {"eventId": "forged"},
        {"expectedStateVersion": True},
        {"expectedStateVersion": 9.0},
    ],
)
def test_message_rejects_untrusted_fields_and_invalid_versions(tools, example, host, unexpected):
    call = example["expectedShare"]
    call["arguments"].update(unexpected)
    assert tools.call_npc_tool(SENDER, call)["outcome"]["error"]["code"] == "INVALID_REQUEST"
    assert not host.events
    with pytest.raises(ContractError) as error:
        tools.call_npc_tool(SENDER, {"name": "apply_approved_share", "arguments": {}})
    assert error.value.code == "INVALID_REQUEST"


@pytest.mark.parametrize(
    ("principal", "field", "new_value"),
    [
        (SENDER, "causationEventId", "other-event"),
        (SENDER, "recipientNpcId", "yeojin"),
        (SENDER, "sourceRef", {"type": "evidence", "id": "E09"}),
        (SENDER, "fragmentId", "other-fragment"),
        (RECIPIENT, "causationEventId", "ev-player-e04"),
    ],
)
def test_share_demands_exact_scoped_candidate(
    tools, session, example, host, principal, field, new_value
):
    before = session.snapshot()
    call = example["expectedShare"]
    args = call["arguments"]
    target = args if field == "causationEventId" else args["candidate"]
    target[field] = new_value
    rejected = receipt(tools, principal, call)
    assert rejected["status"] == "rejected" and rejected["error"]["code"] == "FORBIDDEN"
    assert "테스트 서버의 내부 파일" not in rejected["error"]["message"]
    assert session.snapshot() == before and not host.events


def test_share_rejects_private_source_even_if_host_projects_its_candidate(session, example, host):
    call = example["expectedShare"]
    call["arguments"]["candidate"]["sourceRef"] = {"type": "case_record", "id": "private-source"}
    tools = NpcTools(
        session,
        share_candidates=lambda *_: [call["arguments"]["candidate"]],
        request_share=host.request,
    )
    assert receipt(tools, SENDER, call)["error"]["code"] == "FORBIDDEN"
    assert not host.events


@pytest.mark.parametrize(
    ("principal", "session_id", "code"),
    [
        (None, SESSION, "FORBIDDEN"),
        (NpcPrincipal(SESSION, "investigator"), SESSION, "FORBIDDEN"),
        (NpcPrincipal("other", "haewon"), SESSION, "SESSION_MISMATCH"),
        (SENDER, "other", "SESSION_MISMATCH"),
    ],
)
def test_write_scope_is_checked_before_contacting_host(
    session, example, principal, session_id, code
):
    def unexpected_host_call(*_):
        pytest.fail("권한 검증 전에는 호스트를 호출할 수 없습니다.")

    tools = NpcTools(
        session, share_candidates=unexpected_host_call, request_share=unexpected_host_call
    )
    call = example["expectedShare"]
    call["arguments"]["sessionId"] = session_id
    outcome = tools.call_npc_tool(principal, call)["outcome"]
    assert outcome["error"]["code"] == code
    assert session.snapshot()["entries"] == []


def test_receipt_waits_for_event_and_replay_keeps_original_approval(tools, session, example, host):
    before = session.snapshot()
    call = example["expectedShare"]
    prior_recipient = memories(tools, RECIPIENT)
    assert receipt(tools, SENDER, call) == {
        "status": "accepted",
        "requestId": call["arguments"]["requestId"],
        "eventId": example["approvedEvent"]["eventId"],
        "replayed": False,
    }
    assert session.snapshot() == before

    [event] = host.events
    signal = helpful_share(event)
    assert tools.apply_approved_share(event, relationship_signals=[signal])
    received = memories(tools, RECIPIENT)
    [row] = [row for row in received if row["receivedEventId"] == event["eventId"]]
    assert len(received) == len(prior_recipient) + 1
    assert row["kind"] == "transmitted" and row["direct"] is False
    assert row["originSourceRef"] == SOURCE and row["sourceActorId"] == SENDER.npc_id
    assert row["visibility"] == {"kind": "npc", "npcIds": [RECIPIENT.npc_id]}
    assert row not in memories(tools, SENDER)
    assert relationship(tools, RECIPIENT, "haewon")["value"]["relationship"]["trust"] == 65
    assert relationship(tools, SENDER, "seonwoo")["value"]["relationship"]["trust"] == 84

    replayed = receipt(tools, SENDER, call)
    assert replayed["replayed"] and replayed["eventId"] == event["eventId"]
    changed = deepcopy(call)
    changed["arguments"]["expectedStateVersion"] += 1
    assert receipt(tools, SENDER, changed)["error"]["code"] == "REQUEST_CONFLICT"
    assert receipt(tools, RECIPIENT, call)["error"]["code"] == "FORBIDDEN"
    fresh = deepcopy(call)
    fresh["arguments"]["requestId"] = "fresh-request"
    assert receipt(tools, SENDER, fresh)["error"]["code"] == "FORBIDDEN"
    assert host.events == [event]
    assert not tools.apply_approved_share(event, relationship_signals=[signal])


def test_concurrent_retries_preserve_one_server_event_and_one_local_update(tools, example, host):
    with ThreadPoolExecutor(max_workers=6) as pool:
        receipts = list(
            pool.map(lambda _: receipt(tools, SENDER, example["expectedShare"]), range(6))
        )
        [event] = host.events
        signal = helpful_share(event)
        applied = list(
            pool.map(
                lambda _: tools.apply_approved_share(event, relationship_signals=[signal]), range(6)
            )
        )
    assert {value["eventId"] for value in receipts} == {event["eventId"]}
    assert sum(not value["replayed"] for value in receipts) == 1
    assert sum(applied) == 1
    assert relationship(tools, RECIPIENT, "haewon")["value"]["relationship"]["trust"] == 65


def test_restore_deduplicates_events_and_rejects_cross_session_delivery(
    tools, session, example, host
):
    event = example["approvedEvent"]
    signal = helpful_share(event)
    assert tools.apply_approved_share(event, relationship_signals=[signal])
    snapshot = json.loads(json.dumps(session.snapshot()))
    restored = NpcSession.restore(snapshot, session_id=SESSION, case_version=CASE_VERSION)
    restored_tools = NpcTools(
        restored, share_candidates=host.candidates, request_share=host.request
    )
    assert not restored_tools.apply_approved_share(event, relationship_signals=[signal])
    assert restored.snapshot() == snapshot
    assert memories(restored_tools, RECIPIENT) == memories(tools, RECIPIENT)
    assert relationship(restored_tools, RECIPIENT, "haewon") == relationship(
        tools, RECIPIENT, "haewon"
    )
    tampered = deepcopy(event)
    tampered["payload"]["summary"] = "위조된 내용"
    with pytest.raises(ContractError) as error:
        restored_tools.apply_approved_share(tampered, relationship_signals=[signal])
    assert error.value.code == "REQUEST_CONFLICT"

    duplicate = {**deepcopy(event), "eventId": "ev-duplicate", "sequence": event["sequence"] + 1}
    assert not restored_tools.apply_approved_share(duplicate, relationship_signals=[signal])
    assert memories(restored_tools, RECIPIENT) == memories(tools, RECIPIENT)
    assert relationship(restored_tools, RECIPIENT, "haewon") == relationship(
        tools, RECIPIENT, "haewon"
    )
    assert restored.snapshot()["lastSequence"] == duplicate["sequence"]

    new = NpcSession("new-session", CASE_VERSION)
    new_tools = NpcTools(new, share_candidates=host.candidates, request_share=host.request)
    with pytest.raises(ContractError) as error:
        new_tools.apply_approved_share(event, relationship_signals=[signal])
    assert error.value.code == "SESSION_MISMATCH"
    new_recipient = NpcPrincipal("new-session", RECIPIENT.npc_id)
    assert all(memory["receivedEventId"] is None for memory in memories(new_tools, new_recipient))
    assert relationship(new_tools, new_recipient, "haewon")["value"]["relationship"]["trust"] == 61
    assert new.snapshot()["entries"] == []


def test_distinct_fragments_and_cycle_use_existing_state_rules(tools, example):
    first = deepcopy(example["approvedEvent"])
    first["payload"]["visibility"]["npcIds"] = ["haewon", "seonwoo", "yeojin"]
    assert tools.apply_approved_share(first)
    distinct = {**deepcopy(first), "eventId": "ev-fragment-2", "sequence": first["sequence"] + 1}
    distinct["payload"]["fragmentId"] = "another-fragment"
    assert tools.apply_approved_share(distinct)
    cycle = {
        **deepcopy(first),
        "eventId": "ev-cycle",
        "sequence": distinct["sequence"] + 1,
        "causationEventId": first["eventId"],
    }
    cycle["payload"].update(senderNpcId="seonwoo", recipientNpcId="haewon")
    assert not tools.apply_approved_share(cycle)
    assert not any(row["originSourceRef"] == SOURCE for row in memories(tools, SENDER))
    assert sum(row["originSourceRef"] == SOURCE for row in memories(tools, RECIPIENT)) == 2


@pytest.mark.parametrize("corrupt_receipt", ["missing", "different-request", "timeout"])
def test_uncertain_server_outcome_stays_unknown(session, example, host, corrupt_receipt):
    def request(principal, args, guard):
        approved = host.request(principal, args, guard)
        if corrupt_receipt == "timeout":
            raise TimeoutError
        if corrupt_receipt == "different-request":
            return {**approved, "requestId": "different-request"}
        return {}

    tools = NpcTools(session, share_candidates=host.candidates, request_share=request)
    result = receipt(tools, SENDER, example["expectedShare"])
    assert result["status"] == "failed" and result["application"] == "unknown"
    assert result["error"]["code"] == "RESPONSE_UNAVAILABLE"
    assert len(host.events) == 1 and session.snapshot()["entries"] == []


def test_host_confirmed_not_sent_is_preserved(session, example, host):
    def request(principal, args, guard):
        assert guard()
        return {
            "status": "failed",
            "requestId": args["requestId"],
            "error": {"code": "RESPONSE_UNAVAILABLE", "message": "내부 응답기 장애"},
            "application": "not_sent",
        }

    tools = NpcTools(session, share_candidates=host.candidates, request_share=request)
    result = receipt(tools, SENDER, example["expectedShare"])
    assert result["status"] == "failed" and result["application"] == "not_sent"
    assert result["error"]["code"] == "RESPONSE_UNAVAILABLE"
    assert "내부 응답기" not in result["error"]["message"]
    assert not host.events and session.snapshot()["entries"] == []


def test_host_only_event_entry_validates_type_and_visibility(tools, session, example):
    event = example["approvedEvent"]
    other_type = {**event, "type": "npc_action_applied"}
    with pytest.raises(ContractError) as error:
        tools.apply_approved_share(other_type)
    assert error.value.code == "INVALID_REQUEST"
    event["payload"]["visibility"] = {"kind": "public"}
    with pytest.raises(ContractError) as error:
        tools.apply_approved_share(event)
    assert error.value.code == "FORBIDDEN"
    assert session.snapshot()["entries"] == []
