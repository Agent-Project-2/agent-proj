import asyncio
import json
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import deepcopy
from threading import Barrier

import pytest
from mcp import StdioServerParameters, stdio_server, types
from mcp.server import Server
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelResponse, ToolCallPart, UserPromptPart
from pydantic_ai.models.function import FunctionModel

from agent.app.mcp.connection import connect_stdio
from agent.app.mcp.game_client import GameClient, Tool, sdk_transport
from agent.app.mcp.npc_tools import NpcTools
from agent.app.npc import autonomy
from agent.app.npc.autonomy import DecisionInputs, Limits, NpcRuntime
from agent.app.npc.case_01 import PROFILES
from agent.app.npc.contracts import CONTRACTS, ContractError, Contracts, NpcPrincipal
from agent.app.npc.runtime_store import RuntimeStore
from agent.app.npc.state import NpcSession
from agent.app.skills.runtime import ENDING_FALLBACK, INTERVIEW_SKILL, SOCIAL_SKILL

FIXTURE = json.loads((CONTRACTS / "examples/case-01-npc.json").read_text())
INTERVIEW = FIXTURE["interview"]
SESSION = INTERVIEW["sessionId"]
SPEAKER = INTERVIEW["npcId"]
RECIPIENT = FIXTURE["approvedEvent"]["payload"]["recipientNpcId"]
MEETING_TARGET, RELAY_TARGET = [npc for npc in PROFILES if npc not in {SPEAKER, RECIPIENT}]
INIT = {key: INTERVIEW[key] for key in ("sessionId", "caseId", "caseVersion")}
WORLD = {
    "caseId": "case-01",
    "locationId": "cafe",
    "locationName": "카페",
    "gameMinute": 860,
    "residentIds": [SPEAKER],
    "stateVersion": 9,
}
ACTION = {"type": "request_meeting", "targetNpcId": MEETING_TARGET}
ROOT_ID = "ev-000000000001"
SHARE_ID = "ev-000000000002"


def envelope(name, value, *, version=1):
    return types.CallToolResult(
        content=[],
        structured_content={
            "contractVersion": version,
            "name": name,
            "outcome": {"kind": "ok", "value": value},
        },
        is_error=value.get("status") in {"failed", "rejected"},
    )


def failure(request, application):
    return {
        "status": "failed",
        "requestId": request,
        "application": application,
        "error": {"code": "RESPONSE_UNAVAILABLE", "message": "Unavailable"},
    }


def accepted(request):
    return {"status": "accepted", "requestId": request, "eventId": SHARE_ID, "replayed": False}


def rejected(request, code):
    return {"status": "rejected", "requestId": request, "error": {"code": code, "message": code}}


@pytest.fixture
def contracts():
    return Contracts()


@pytest.fixture
def store(tmp_path):
    return RuntimeStore(tmp_path / "npc.db")


def client(contracts, store, transport, *, actor=SPEAKER, npc=True, **options):
    return GameClient(
        session_id=SESSION,
        actor_id=actor,
        npc=npc,
        transport=transport,
        contracts=contracts,
        store=store,
        authorize=lambda *_: True,
        **options,
    )


def test_retry_same_path_input_and_id(contracts, store):
    writes, delays = [], []

    async def transport(name, args):
        if name == Tool.WORLD:
            return envelope(name, WORLD)
        writes.append((name, args))
        receipt = (
            failure(args["requestId"], "not_sent")
            if len(writes) < 3
            else accepted(args["requestId"])
        )
        return envelope(name, receipt)

    async def sleep(delay):
        delays.append(delay)

    game = client(contracts, store, transport, sleep=sleep)
    result = asyncio.run(game.write(Tool.NPC_ACTION, action=ACTION, causationEventId=ROOT_ID))
    assert result["status"] == "accepted"
    assert delays == [1, 3]
    assert writes == [writes[0]] * 3


@pytest.mark.parametrize("final", ["found", "not_applied"])
def test_uncertain_blocks_writes_across_clients_and_throttles_lookup(
    contracts, store, final, tmp_path
):
    now = [0]
    lookups = []
    writes = []

    async def transport(name, args):
        if name == Tool.WORLD:
            return envelope(name, WORLD)
        request = args["requestId"]
        if name == Tool.RESULT:
            lookups.append(request)
            value = {"status": ["pending", "unconfirmed", final][len(lookups) - 1]}
            if value["status"] == "found":
                value["receipt"] = accepted(request)
            return envelope(name, value)
        writes.append(request)
        raise OSError("lost connection after sending")

    async def run():
        game = client(contracts, store, transport, clock=lambda: now[0])
        args = {"action": ACTION, "causationEventId": ROOT_ID}
        assert (await game.write(Tool.NPC_ACTION, **args))["status"] == "pending"
        reopened = client(
            contracts, RuntimeStore(tmp_path / "npc.db"), transport, clock=lambda: now[0]
        )
        assert (await reopened.write(Tool.NPC_ACTION, **args))["status"] == "pending"
        assert (await reopened.poll())["status"] == "pending"
        assert lookups == writes
        now[0] = 3
        assert (await reopened.poll())["status"] == "unconfirmed"
        now[0] = 34
        assert (await reopened.poll())["status"] == final
        assert await reopened.poll() is None

    asyncio.run(run())
    assert lookups == writes * 3


@pytest.mark.parametrize("version", [None, True, 2])
def test_version_and_scope_rejected_before_write(contracts, store, version):
    calls = []

    async def transport(name, args):
        calls.append(name)
        result = envelope(name, WORLD, version=version)
        if version is None:
            del result.structured_content["contractVersion"]
        return result

    async def run():
        game = client(contracts, store, transport)
        with pytest.raises(ContractError, match="authenticated scope"):
            await game.read(Tool.MEMORY, npcId=RECIPIENT)
        with pytest.raises(ContractError):
            await game.write(Tool.PRESENT, npcId=SPEAKER, evidenceId="E04")
        with pytest.raises(ContractError):
            await game.write(
                Tool.NPC_ACTION, action=ACTION, causationEventId=ROOT_ID, requestId="model-id"
            )
        with pytest.raises(ContractError):
            await game.read("unexpected")
        assert (await game.write(Tool.NPC_ACTION, action=ACTION, causationEventId=ROOT_ID))[
            "status"
        ] == "withheld"

    asyncio.run(run())
    assert calls == [Tool.WORLD]


def event(action=None):
    return {
        "eventId": ROOT_ID,
        "sessionId": SESSION,
        "sequence": 1,
        "type": "player_action_applied",
        "actorId": "investigator",
        "requestId": INTERVIEW["requestId"],
        "causationEventId": None,
        "locationId": "cafe",
        "gameMinute": 860,
        "recordedAt": "2026-12-05T12:30:00.000Z",
        "visibility": {"kind": "public"},
        "payload": {"action": action or INTERVIEW["action"]},
        "summary": "공개 행동",
    }


def approved_share():
    old = FIXTURE["approvedEvent"]
    return {
        **old,
        "eventId": SHARE_ID,
        "causationEventId": ROOT_ID,
        "sequence": 2,
        "recordedAt": "2026-12-05T12:30:00.000Z",
        "actorId": SPEAKER,
        "locationId": "cafe",
        "visibility": old["payload"]["visibility"],
        "summary": "공유 승인",
    }


def page(*events, scanned=None):
    last = events[-1]["sequence"] if events else None
    scanned = last if scanned is None else scanned
    return {
        "events": list(events),
        "lastDeliveredSequence": last,
        "scannedThroughSequence": scanned,
        "latestSequence": scanned,
        "hasMore": False,
    }


def scripted(choose):
    prompts = []

    async def reply(messages, info):
        prompt = json.loads(
            next(part.content for part in messages[0].parts if isinstance(part, UserPromptPart))
        )
        if not any(entry.active for entry in info.model_request_parameters.deferred_capabilities):
            prompts.append(prompt)
            skill = SOCIAL_SKILL if prompt["task"] == "npc_event_action" else INTERVIEW_SKILL
            name, args = "load_capability", {"id": skill}
        else:
            name, args = "submit_judgment", await choose(prompt)
        return ModelResponse(parts=[ToolCallPart(name, args)])

    return FunctionModel(reply), prompts


def runtime(contracts, store, model, clients, *, limits=Limits(), project=None):
    def project_default(principal, cause, world):
        interview = INTERVIEW
        if principal.npc_id != SPEAKER:
            interview = {
                **interview,
                "npcId": principal.npc_id,
                "presentedEvidence": None,
                "action": {
                    "type": "question",
                    "npcId": principal.npc_id,
                    "text": "기록을 아시나요?",
                },
            }
        return DecisionInputs(interview, 9, pressure=10, actions=(ACTION,))

    host = NpcRuntime(
        case_version=INIT["caseVersion"],
        store=store,
        contracts=contracts,
        model=model,
        client=clients,
        project=project or project_default,
        related=lambda _: [SPEAKER, RECIPIENT, MEETING_TARGET],
        effects=lambda _: ([], ()),
        limits=limits,
    )
    host.activate(INIT, host.initialize(INIT))
    return host


async def consume(host, response):
    async def fetch(_, __):
        return response

    return await host.consume(SESSION, fetch)


def test_approved_event_causality_judgment_and_replay(contracts, store, caplog):
    async def choose(prompt):
        assert "sequence" not in json.dumps(prompt).lower()
        assert SESSION not in json.dumps(prompt)
        return {"candidate": 1 if prompt["received_sources"] else None, "grounds": []}

    model, prompts = scripted(choose)
    calls = []

    async def transport(name, args):
        calls.append(name)
        return envelope(name, WORLD if name == Tool.WORLD else accepted(args["requestId"]))

    host = runtime(
        contracts, store, model, lambda p: client(contracts, store, transport, actor=p.npc_id)
    )
    caplog.set_level("INFO")

    async def run():
        result = await consume(host, page(event(), approved_share()))
        assert [row["status"] for row in result] == ["withheld", "accepted"]
        assert result[1]["npcId"] == RECIPIENT
        assert (await consume(host, page(event(), approved_share()))) == []
        host.initialize(INIT)
        assert store.load(SESSION)["afterSequence"] == 2
        assert (await consume(host, page(scanned=4))) == []
        resumed = runtime(contracts, store, model, lambda _: pytest.fail("unexpected write"))
        assert store.load(SESSION)["afterSequence"] == 4
        changed = {**approved_share(), "summary": "conflict"}
        with pytest.raises(ContractError) as error:
            await consume(resumed, page(changed, scanned=4))
        assert error.value.code == "REQUEST_CONFLICT"
        assert store.load(SESSION)["afterSequence"] == 4

    asyncio.run(run())
    assert calls == [Tool.WORLD, Tool.NPC_ACTION]
    assert prompts[1]["received_sources"]
    assert not prompts[0]["received_sources"]
    assert "loaded=social-decision" in caplog.text
    assert "skill=social-decision version=2.1" in caplog.text
    assert f"changed_npcs={(RECIPIENT,)}" in caplog.text
    assert FIXTURE["approvedEvent"]["payload"]["summary"] not in caplog.text


def test_routine_and_budget_persist_across_runtime_restart(contracts, store):
    async def choose(_):
        return {"candidate": None, "grounds": []}

    model, prompts = scripted(choose)
    limits = Limits(session_requests=1, npcs_per_event=2)
    host = runtime(contracts, store, model, lambda _: pytest.fail("unexpected MCP"), limits=limits)
    travel = event({"type": "travel", "locationId": "square"})
    major = {**event(), "sequence": 2, "eventId": SHARE_ID}

    async def run():
        assert await consume(host, page(travel)) == []
        assert not prompts
        result = await consume(host, page(major))
        assert result[0]["reason"] == "session_budget"
        resumed = runtime(
            contracts, store, model, lambda _: pytest.fail("unexpected MCP"), limits=limits
        )
        response = await resumed.respond_interview(
            NpcPrincipal(SESSION, SPEAKER), DecisionInputs(INTERVIEW, 9)
        )
        assert response.failure == "session_budget"
        assert response.requests == 0

    asyncio.run(run())
    assert len(prompts) == 1


def test_server_budget_denials_leave_both_counters_unchanged(store):
    store.initialize("first", {})
    store.initialize("second", {})
    assert store.reserve_model_request("first", 0, 2) == "session_budget"
    assert store.reserve_model_request("first", 1, 0) == "server_budget"
    assert store.model_requests_used() == 0
    assert store.reserve_model_request("first", 1, 1) is None
    assert store.reserve_model_request("first", 1, 2) == "session_budget"
    assert store.reserve_model_request("second", 1, 1) == "server_budget"
    assert store.model_requests_used() == 1
    assert store.reserve_model_request("second", 1, 2) is None
    assert store.model_requests_used() == 2


def test_server_budget_serializes_connections_and_survives_reopen(tmp_path):
    path = tmp_path / "npc.db"
    stores = [RuntimeStore(path), RuntimeStore(path)]
    ready = Barrier(len(stores), timeout=5)

    def reserve(index):
        store = stores[index]
        session = f"session-{index}"
        store.initialize(session, {})
        ready.wait()
        return store.reserve_model_request(session, 1, 1)

    with ThreadPoolExecutor(max_workers=len(stores)) as executor:
        assert set(executor.map(reserve, range(len(stores)))) == {None, "server_budget"}

    reopened = RuntimeStore(path)
    reopened.initialize("replacement", {})
    assert reopened.reserve_model_request("replacement", 1, 1) == "server_budget"
    assert reopened.model_requests_used() == 1


def test_server_budget_carries_over_existing_session_attempts(tmp_path):
    path = tmp_path / "legacy.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            """CREATE TABLE npc_checkpoint (
                session TEXT PRIMARY KEY, payload TEXT NOT NULL, requests INTEGER DEFAULT 0
            )"""
        )
        db.execute("INSERT INTO npc_checkpoint VALUES ('legacy', '{}', 2)")
    store = RuntimeStore(path)
    assert store.model_requests_used() == 2
    assert store.reserve_model_request("legacy", 3) is None
    assert RuntimeStore(path).model_requests_used() == 3


@pytest.fixture
def incomplete_verdict():
    return next(
        row["expected"]
        for row in json.loads((CONTRACTS / "examples/deduction.json").read_text())
        if row["expected"].get("ending") == "incomplete"
    )


def test_server_budget_reuses_all_product_fallbacks(contracts, store, caplog, incomplete_verdict):
    async def unexpected(_):
        pytest.fail("The second model turn must be blocked")

    model, prompts = scripted(unexpected)
    host = runtime(
        contracts,
        store,
        model,
        lambda _: pytest.fail("No behavior should be sent to MCP"),
        limits=Limits(server_requests=1),
    )
    caplog.set_level("INFO", logger="agent.app.npc.runtime_store")
    principal = NpcPrincipal(SESSION, SPEAKER)

    async def run():
        response = await host.respond_interview(principal, DecisionInputs(INTERVIEW, 9))
        assert response.failure == "server_budget"
        assert response.requests == 1
        assert response.value["status"] == "fallback"
        assert response.value["basisRefs"] == []

        results = await consume(host, page(event()))
        assert results and all(
            row["status"] == "withheld" and row["reason"] == "server_budget" for row in results
        )

        reaction = await host.respond_ending(principal, incomplete_verdict, INTERVIEW, [])
        assert reaction["status"] == "fallback"
        assert reaction["text"] == ENDING_FALLBACK["incomplete"]
        assert reaction["basisRefs"] == []

    asyncio.run(run())
    assert len(prompts) == 1
    assert store.model_requests_used() == 1
    assert "reason=server_budget used=1 limit=1 remaining=0" in caplog.text
    assert SESSION not in caplog.text


@pytest.mark.parametrize(
    ("limits", "reason", "requests"),
    [
        (Limits(), "timeout", 0),
        (Limits(session_requests=1), "session_budget", 1),
        (Limits(server_requests=1), "server_budget", 1),
    ],
)
def test_ending_uses_remaining_deadline_and_reports_budget_denial(
    contracts, store, incomplete_verdict, limits, reason, requests
):
    async def unexpected(_):
        pytest.fail("No submission should reach the model")

    model, prompts = scripted(unexpected)
    host = runtime(contracts, store, model, lambda _: pytest.fail("unexpected MCP"), limits=limits)
    diagnostics = []

    async def run():
        now = asyncio.get_running_loop().time()
        return await host.respond_ending(
            NpcPrincipal(SESSION, SPEAKER),
            incomplete_verdict,
            INTERVIEW,
            [],
            deadline=now if reason == "timeout" else now + 5,
            on_judgment=diagnostics.append,
        )

    reaction = asyncio.run(run())
    [judgment] = diagnostics
    assert reaction["text"] == ENDING_FALLBACK["incomplete"]
    assert reaction["status"] == "fallback" and reaction["basisRefs"] == []
    assert judgment.failure == reason
    assert judgment.stage == ("judgment_submission" if requests else "skill_setup")
    assert judgment.requests == judgment.responses == len(prompts) == requests
    assert store.model_requests_used() == requests


def test_stale_refresh_rejudges_with_new_request_without_applying_receipt(contracts, store):
    async def choose(_):
        return {"candidate": 1, "grounds": []}

    model, prompts = scripted(choose)
    writes, projected = [], []

    async def transport(name, args):
        if name == Tool.WORLD:
            return envelope(name, {**WORLD, "stateVersion": 9 + len(writes)})
        writes.append(args)
        value = (
            rejected(args["requestId"], "STALE_STATE")
            if len(writes) == 1
            else accepted(args["requestId"])
        )
        return envelope(name, value)

    def project(_, __, world):
        projected.append(world)
        return DecisionInputs(INTERVIEW, 9, actions=(ACTION,))

    host = runtime(
        contracts, store, model, lambda _: client(contracts, store, transport), project=project
    )
    [result] = asyncio.run(consume(host, page(event())))
    assert result["status"] == "accepted"
    assert [row["expectedStateVersion"] for row in writes] == [9, 10]
    assert writes[0]["requestId"] != writes[1]["requestId"]
    assert len(prompts) == 2 and projected[0] is None and projected[1]["stateVersion"] == 10
    assert [row["event"]["eventId"] for row in store.load(SESSION)["snapshot"]["entries"]] == [
        ROOT_ID
    ]


def test_session_swap_drops_delayed_model_and_page(contracts, store):
    entered, release = asyncio.Event(), asyncio.Event()

    async def choose(_):
        entered.set()
        await release.wait()
        return {"candidate": 1, "grounds": []}

    model, _ = scripted(choose)
    host = runtime(contracts, store, model, lambda _: pytest.fail("old model reached MCP"))
    other = {**INIT, "sessionId": "new-session"}

    async def run():
        task = asyncio.create_task(consume(host, page(event())))
        await asyncio.wait_for(entered.wait(), timeout=5)
        host.activate(other, host.initialize(other))
        release.set()
        assert await task == []
        assert store.load("new-session")["afterSequence"] == 0

    asyncio.run(run())


@pytest.mark.parametrize(
    "kind, expected",
    [
        ("timeout", "timeout"),
        ("model_error", "model_error"),
        ("malformed", "invalid_judgment"),
    ],
)
def test_interview_falls_back(contracts, store, kind, expected):
    async def choose(_):
        if kind == "timeout":
            await asyncio.sleep(5)
        if kind == "model_error":
            raise ModelHTTPError(500, "stub")
        return {"invalid": "field"}

    model, _ = scripted(choose)
    host = runtime(
        contracts,
        store,
        model,
        lambda _: pytest.fail("unexpected MCP"),
        limits=Limits(skill_timeout=0.1) if kind == "timeout" else Limits(),
    )
    result = asyncio.run(
        host.respond_interview(NpcPrincipal(SESSION, SPEAKER), DecisionInputs(INTERVIEW, 9))
    )
    assert result.failure == expected
    assert result.value["status"] == "fallback"
    assert store.model_requests_used() == 2


@pytest.mark.parametrize("ending", [False, True])
def test_cancelled_model_attempt_keeps_reservation(contracts, store, incomplete_verdict, ending):
    entered = asyncio.Event()

    async def wait_for_cancel(_):
        entered.set()
        await asyncio.Future()

    model, _ = scripted(wait_for_cancel)
    host = runtime(
        contracts,
        store,
        model,
        lambda _: pytest.fail("unexpected MCP"),
        limits=Limits(server_requests=2),
    )

    async def run():
        principal = NpcPrincipal(SESSION, SPEAKER)
        operation = (
            host.respond_ending(principal, incomplete_verdict, INTERVIEW, [])
            if ending
            else host.respond_interview(principal, DecisionInputs(INTERVIEW, 9))
        )
        task = asyncio.create_task(operation)
        await asyncio.wait_for(entered.wait(), timeout=5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run())
    assert store.model_requests_used() == 2
    assert store.reserve_model_request(SESSION, 40, 2) == "server_budget"


def test_official_stdio_uses_authenticated_versioned_envelope(contracts, store):
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "agent.tests.test_npc_runtime"]
    )

    async def run():
        async with connect_stdio(params) as connection:
            assert connection is not None
            transport = sdk_transport(
                lambda: connection, credential_metadata={"grant": "test-grant"}
            )
            game = client(contracts, store, transport)
            scope = NpcPrincipal(SESSION, SPEAKER)
            result = await game.read(Tool.MEMORY, npcId=scope.npc_id)
            assert result["kind"] == "ok"
            assert all(row["ownerNpcId"] == scope.npc_id for row in result["value"]["memories"])
            assert (await game.write(Tool.NPC_ACTION, action=ACTION, causationEventId=ROOT_ID))[
                "status"
            ] == "accepted"

    asyncio.run(run())


async def serve():
    state = NpcSession(SESSION, INIT["caseVersion"])
    tools = NpcTools(state, share_candidates=lambda *_: (), request_share=lambda *_: {})

    async def call_tool(_, params):
        name, args = params.name, params.arguments
        if (params.meta or {}).get("grant") != "test-grant":
            return types.CallToolResult(content=[], is_error=True)
        if name == Tool.MEMORY:
            result = tools.call_npc_tool(
                NpcPrincipal(SESSION, SPEAKER), {"name": name, "arguments": args}
            )
            return envelope(name, result["outcome"]["value"])
        return envelope(name, WORLD if name == Tool.WORLD else accepted(args["requestId"]))

    async def list_tools(_, __):
        return types.ListToolsResult(
            tools=[
                types.Tool(name=tool.value, inputSchema={"type": "object"})
                for tool in (Tool.MEMORY, Tool.WORLD, Tool.NPC_ACTION)
            ]
        )

    server = Server("npc-runtime-test", on_call_tool=call_tool, on_list_tools=list_tools)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(serve())


def test_polled_stale_replans_once(contracts, store):
    async def choose(_):
        return {"candidate": 1, "grounds": []}

    model, prompts = scripted(choose)
    writes = []
    now = [0]

    async def transport(name, args):
        if name == Tool.WORLD:
            return envelope(name, {**WORLD, "stateVersion": 9 + len(writes)})
        if name == Tool.RESULT:
            receipt = rejected(args["requestId"], "STALE_STATE")
            value = (
                {"status": "pending"} if now[0] == 0 else {"status": "found", "receipt": receipt}
            )
            return envelope(name, value)
        writes.append(args)
        return envelope(name, failure(args["requestId"], "unknown"))

    game = client(contracts, store, transport, clock=lambda: now[0])
    host = runtime(contracts, store, model, lambda _: game)

    async def run():
        [first] = await consume(host, page(event()))
        assert first["status"] == "pending"
        now[0] = 3
        retried = await host.poll(NpcPrincipal(SESSION, SPEAKER))
        assert retried["status"] == "found"
        assert retried["receipt"]["error"]["code"] == "STALE_STATE"
        assert await host.poll(NpcPrincipal(SESSION, SPEAKER)) is None

    asyncio.run(run())
    assert len(writes) == len(prompts) == 2
    assert writes[0]["requestId"] != writes[1]["requestId"]


def test_page_with_foreign_event_rolls_back_and_delayed_page_is_discarded(contracts, store):
    model = FunctionModel(lambda *_: pytest.fail("unexpected model"))
    host = runtime(contracts, store, model, lambda _: pytest.fail("unexpected MCP"))
    other = {**INIT, "sessionId": "new-session"}

    async def run():
        with pytest.raises(ContractError) as error:
            await consume(host, page(event(), {**approved_share(), "sessionId": "other"}))
        assert error.value.code == "SESSION_MISMATCH"
        assert store.load(SESSION)["afterSequence"] == 0

        async def fetch(_, __):
            host.activate(other, host.initialize(other))
            return page(event())

        assert await host.consume(SESSION, fetch) == []
        assert (
            store.load(SESSION)["afterSequence"] == store.load("new-session")["afterSequence"] == 0
        )

    asyncio.run(run())


def test_npc_and_chain_limits(contracts, store):
    async def choose(_):
        return {"candidate": None, "grounds": []}

    model, prompts = scripted(choose)
    host = runtime(contracts, store, model, lambda _: pytest.fail("unexpected MCP"))
    inspect = event({"type": "inspect", "objectId": "public-object"})
    received = deepcopy(approved_share())
    received["payload"]["visibility"] = {"kind": "npc", "npcIds": [RECIPIENT, RELAY_TARGET]}
    audience = {"kind": "npc", "npcIds": [RELAY_TARGET]}
    chained = {
        **received,
        "sequence": 3,
        "eventId": "ev-000000000003",
        "causationEventId": SHARE_ID,
        "actorId": RECIPIENT,
        "visibility": audience,
        "payload": {
            **received["payload"],
            "senderNpcId": RECIPIENT,
            "recipientNpcId": RELAY_TARGET,
            "visibility": audience,
        },
    }

    async def run():
        results = await consume(host, page(inspect, received, chained))
        assert [(row["eventId"], row["npcId"]) for row in results] == [
            (ROOT_ID, SPEAKER),
            (ROOT_ID, RECIPIENT),
            (SHARE_ID, RECIPIENT),
        ]
        assert store.load(SESSION)["afterSequence"] == 3

    asyncio.run(run())
    assert len(prompts) == 3


@pytest.mark.parametrize("pressure, expected", [(10, "accepted"), (80, "withheld")])
def test_share_uses_host_candidate_and_session_relationship(contracts, store, pressure, expected):
    candidate = FIXTURE["expectedShare"]["arguments"]["candidate"]

    async def choose(prompt):
        trust = next(
            row["trust"] for row in prompt["relationships"] if row["toActorId"] == RECIPIENT
        )
        if trust >= 60 and prompt["pressure"] < 50:
            return {"candidate": 1, "grounds": [], "reason": "sufficient_trust"}
        return {"candidate": None, "grounds": [], "reason": "pressure"}

    def project(_, __, ___):
        return DecisionInputs(INTERVIEW, 9, pressure=pressure, shares=(candidate,))

    model, prompts = scripted(choose)
    writes = []

    async def transport(name, args):
        if name == Tool.WORLD:
            return envelope(name, WORLD)
        writes.append((name, args))
        return envelope(name, accepted(args["requestId"]))

    game = client(contracts, store, transport)
    host = runtime(contracts, store, model, lambda _: game, project=project)
    [result] = asyncio.run(consume(host, page(event())))
    assert result["status"] == expected
    assert prompts[0]["pressure"] == pressure
    if expected == "accepted":
        [(tool, args)] = writes
        assert tool == Tool.SHARE and args["candidate"] == candidate
        assert args["causationEventId"] == ROOT_ID
    else:
        assert not writes
    assert len(store.load(SESSION)["snapshot"]["entries"]) == 1


def test_interview_deadline_includes_waiting_for_host_lock(contracts, store, monkeypatch):
    monkeypatch.setattr(autonomy, "INTERVIEW_DEADLINE_SECONDS", 0.02)
    model = FunctionModel(lambda *_: pytest.fail("late interview reached the model"))
    host = runtime(contracts, store, model, lambda _: pytest.fail("unexpected MCP"))

    async def run():
        async with host._lock:
            result = await host.respond_interview(
                NpcPrincipal(SESSION, SPEAKER), DecisionInputs(INTERVIEW, 9)
            )
        assert result is None

    asyncio.run(run())


def test_interrupted_after_checkpoint_restarts_without_replaying_proposal(
    contracts, store, tmp_path, monkeypatch
):
    model = FunctionModel(lambda *_: pytest.fail("interrupted event reached the model"))
    host = runtime(contracts, store, model, lambda _: pytest.fail("unexpected MCP"))

    async def interrupt(*_):
        raise asyncio.CancelledError

    monkeypatch.setattr(host, "_decide", interrupt)

    async def run():
        with pytest.raises(asyncio.CancelledError):
            await consume(host, page(event()))
        reopened = RuntimeStore(tmp_path / "npc.db")
        restored = runtime(contracts, reopened, model, lambda _: pytest.fail("unexpected MCP"))
        assert reopened.load(SESSION)["afterSequence"] == 1
        assert await consume(restored, page(event())) == []

    asyncio.run(run())


@pytest.mark.parametrize(
    ("operation", "approved"), [("publish", True), ("publish", False), ("correct", True)]
)
def test_statement_action_and_approval_are_separate(contracts, store, operation, approved):
    example = json.loads(
        (CONTRACTS / "examples/official-statements.json").read_text(encoding="utf-8")
    )
    candidate = dict(example["statementCandidates"][operation == "correct"], speakerNpcId=SPEAKER)
    action = {key: value for key, value in example[operation].items() if key != "utterance"}
    line = example["publish"]["utterance"] if operation == "publish" else "PRIVATE_CANARY"
    writes = []

    async def choose(prompt):
        [entry] = prompt["candidates"]
        assert entry["canonicalText"] == candidate["canonicalText"]
        return {"candidate": entry["number"], "statement_utterance": line}

    async def transport(name, args):
        if name == Tool.WORLD:
            return envelope(name, WORLD)
        assert name == Tool.NPC_ACTION
        writes.append(args)
        receipt = (
            accepted(args["requestId"]) if approved else rejected(args["requestId"], "UNAVAILABLE")
        )
        return envelope(name, receipt)

    model, _ = scripted(choose)
    host = runtime(
        contracts,
        store,
        model,
        lambda p: client(contracts, store, transport, actor=p.npc_id),
        project=lambda p, *_: (
            DecisionInputs(INTERVIEW, 9, actions=(action,), statement_candidates=(candidate,))
            if p.npc_id == SPEAKER
            else None
        ),
    )

    def statement_event(record, sequence):
        return {
            **event(),
            "eventId": record["eventId"],
            "type": "statement_published",
            "sequence": sequence,
            "causationEventId": ROOT_ID,
            "actorId": SPEAKER,
            "summary": record["text"],
            "payload": record,
        }

    async def run():
        cause = event()
        [result] = await consume(host, page(cause))
        assert result["status"] == ("accepted" if approved else "rejected")
        [args] = writes
        expected = {**action, "utterance": line} if operation == "publish" else action
        assert args["action"] == expected
        assert await consume(host, page(cause)) == []
        assert len(writes) == 1
        assert all(
            row["event"]["type"] != "statement_published"
            for row in store.load(SESSION)["snapshot"]["entries"]
        )

        if not approved:
            return
        original = {**example["approvedRecord"], "speakerNpcId": SPEAKER}
        events = [statement_event(original, 2)]
        if operation == "correct":
            corrected = {
                **original,
                "statementId": "st-fixture-delivery-room-correction",
                "eventId": "ev-000000000003",
                "text": candidate["canonicalText"],
                "basisRefs": candidate["basisRefs"],
                "correctsStatementId": original["statementId"],
            }
            del corrected["utterance"]
            events.append(statement_event(corrected, 3))
        results = await consume(host, page(*events))
        assert all(row["status"] == "withheld" for row in results)
        assert await consume(host, page(*events)) == []
        committed = [
            row["event"]["payload"]
            for row in store.load(SESSION)["snapshot"]["entries"]
            if row["event"]["type"] == "statement_published"
        ]
        assert committed == [approved_event["payload"] for approved_event in events]
        assert len(writes) == 1

    asyncio.run(run())


def test_interview_statement_stays_in_same_turn_without_mcp_write(contracts, store, caplog):
    example = json.loads(
        (CONTRACTS / "examples/official-statements.json").read_text(encoding="utf-8")
    )
    candidate = {**example["statementCandidates"][0], "speakerNpcId": SPEAKER}

    async def choose(_):
        return {"purpose": "answer", "grounds": [], "statement_candidate": 1}

    model, _ = scripted(choose)
    host = runtime(contracts, store, model, lambda _: pytest.fail("interview wrote to MCP"))
    caplog.set_level("INFO", logger=autonomy.__name__)
    principal = NpcPrincipal(SESSION, SPEAKER)
    proposal = asyncio.run(
        host.respond_interview(
            principal, DecisionInputs(INTERVIEW, 9, statement_candidates=(candidate,))
        )
    )
    assert proposal.value["requestId"] == INTERVIEW["requestId"]
    assert proposal.value["statementCandidateId"] == candidate["candidateId"]
    assert "utterance" not in proposal.value
    assert store.load(SESSION)["snapshot"]["entries"] == []
    assert "skill=interview-judgment version=2.6" in caplog.text
    assert "model_seconds=" in caplog.text and "output_seconds=" in caplog.text
