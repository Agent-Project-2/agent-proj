"""Exercise the A composition with real HTTP routes, game storage and MCP SDK."""

import asyncio
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "game/server")]

from app.mcp.game_tools import Principal  # noqa: E402
from app.mcp.server import GRANT_META_KEY, Grant  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from mcp import Client  # noqa: E402
from pydantic_ai.messages import ModelResponse, ToolCallPart, UserPromptPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

from agent.app.game_runtime import game_execution  # noqa: E402
from agent.app.npc.autonomy import DecisionInputs  # noqa: E402
from agent.app.npc.contracts import CONTRACTS, ContractError, NpcPrincipal  # noqa: E402
from agent.app.npc.relationships import (  # noqa: E402
    RelationshipSignalKind,
    VerifiedRelationshipSignal,
)
from agent.app.npc.runtime_store import RuntimeStore  # noqa: E402

EXAMPLE = json.loads((CONTRACTS / "examples/case-01-npc.json").read_text())
SHARE = EXAMPLE["approvedEvent"]["payload"]
SENDER, RECIPIENT = SHARE["senderNpcId"], SHARE["recipientNpcId"]
CANDIDATE = EXAMPLE["expectedShare"]["arguments"]["candidate"]


async def scenario(root):
    grants = {}
    prompts = []
    cause = None
    game_db, npc_db = root / "game.sqlite", root / "npc.sqlite"

    def fragments(game, npc, event_id):
        if npc == SENDER and event_id == cause:
            return [{"candidate": CANDIDATE, "summary": SHARE["summary"]}]
        return []

    def project(game, principal, event, world):
        if event["type"] != "information_shared":
            return None
        return DecisionInputs(
            {
                **EXAMPLE["interview"],
                "sessionId": principal.session_id,
                "npcId": principal.npc_id,
                "requestId": "followup",
                "action": {
                    "type": "question",
                    "npcId": principal.npc_id,
                    "text": "확인해 주시겠어요?",
                },
                "presentedEvidence": None,
                "previousTurns": [],
            },
            game.state_version,
            actions=({"type": "move", "locationId": "clinic"},),
        )

    async def fixed(messages, info):
        prompt = json.loads(
            next(
                part.content
                for message in messages
                for part in message.parts
                if isinstance(part, UserPromptPart)
            )
        )
        prompts.append(prompt)
        if not any(entry.active for entry in info.model_request_parameters.deferred_capabilities):
            skill = (
                "social-decision" if prompt["task"] == "npc_event_action" else "interview-judgment"
            )
            tool, arguments = "load_capability", {"id": skill}
        elif prompt["task"] == "npc_event_action":
            assert prompt["received_sources"]
            tool, arguments = "submit_judgment", {"candidate": 1, "grounds": []}
        elif prompt.get("statement_candidates"):
            tool, arguments = (
                "submit_judgment",
                {
                    "purpose": "answer",
                    "grounds": [],
                    "statement_candidate": 1,
                    "statement_utterance": prompt["statement_candidates"][0]["canonicalText"],
                },
            )
        else:
            tool, arguments = "submit_judgment", {"invalid": "force fallback"}
        return ModelResponse(parts=[ToolCallPart(tool, arguments)])

    def effects(event):
        if event["type"] != "information_shared":
            return [], ()
        payload = event["payload"]
        source = payload["originSourceRef"]
        signal = VerifiedRelationshipSignal(
            payload["recipientNpcId"],
            payload["senderNpcId"],
            RelationshipSignalKind.HELPFUL_SHARE,
            f"{source['type']}/{source['id']}/{payload['fragmentId']}",
        )
        return [], (signal,)

    options = {
        "model": FunctionModel(fixed),
        "project": project,
        "related": lambda _: (),
        "effects": effects,
        "fragments": fragments,
    }
    with game_execution(game_db, npc_db, grants, **options) as (app, server, bridge):
        with TestClient(app) as http:
            initial = http.get("/api/session")
            assert initial.status_code == 200
            session = initial.json()["sessionId"]
            assert RuntimeStore(npc_db).load(session)["afterSequence"] == 0
            assert http.get("/api/session").json()["sessionId"] == session
            for actor in (SENDER, RECIPIENT):
                grants[actor] = Grant(session, Principal.npc(actor))
            grants["investigator"] = Grant(session, Principal.investigator())

            def act(request_id, action):
                return http.post(
                    "/api/actions",
                    json={"sessionId": session, "requestId": request_id, "action": action},
                )

            assert act("clinic", {"type": "travel", "locationId": "clinic"}).status_code == 200
            assert act("cafe", {"type": "travel", "locationId": "cafe"}).status_code == 200
            game = app.state.store.load(bridge.case, session)
            cause = game.event_page(SENDER, 0)["events"][-1]["eventId"]
            recipient_cause = game.event_page(RECIPIENT, 0)["events"][-1]["eventId"]
            async with Client(server) as sdk:

                async def call(name, actor, fields):
                    result = await sdk.call_tool(
                        name, {"sessionId": session, **fields}, meta={GRANT_META_KEY: actor}
                    )
                    return result.structured_content["outcome"]

                assert {"send_message", "get_relationship", "get_npc_memory"} <= {
                    row.name for row in (await sdk.list_tools()).tools
                }
                assert await bridge.consume(session, sdk) == []
                assert not prompts
                assert (await call("get_npc_memory", "investigator", {"npcId": SENDER}))["error"][
                    "code"
                ] == "FORBIDDEN"
                assert (await call("get_npc_memory", SENDER, {"npcId": RECIPIENT}))["error"][
                    "code"
                ] == "FORBIDDEN"
                assert (await call("get_relationship", SENDER, {"targetActorId": RECIPIENT}))[
                    "kind"
                ] == "ok"
                send = {"requestId": "share", "candidate": CANDIDATE, "causationEventId": cause}
                apart = await call("send_message", SENDER, {**send, "requestId": "apart"})
                assert apart["value"]["error"]["code"] == "NOT_HERE"
                move = await call(
                    "request_npc_action",
                    RECIPIENT,
                    {
                        "requestId": "move",
                        "causationEventId": recipient_cause,
                        "action": {"type": "move", "locationId": "cafe"},
                    },
                )
                assert move["value"]["status"] == "accepted"
                before = http.get("/api/session").json()["stateVersion"]
                receipt = (await call("send_message", SENDER, send))["value"]
                assert receipt["status"] == "accepted"
                assert http.get("/api/session").json()["stateVersion"] == before
                event_id = receipt["eventId"]
                assert (
                    not RuntimeStore(npc_db).load(session)["snapshot"]["entries"][-1]["event"][
                        "eventId"
                    ]
                    == event_id
                )
                assert (await call("send_message", SENDER, send))["value"]["replayed"]
                assert (await call("send_message", SENDER, {**send, "expectedStateVersion": 0}))[
                    "value"
                ]["error"]["code"] == "REQUEST_CONFLICT"
                lookup = await call("get_action_result", SENDER, {"requestId": "share"})
                assert lookup["value"]["receipt"]["eventId"] == event_id
                original = await call("get_relationship", RECIPIENT, {"targetActorId": SENDER})
                original_trust = original["value"]["relationship"]["trust"]
                [followup] = await bridge.consume(session, sdk)
                assert followup["npcId"] == RECIPIENT and followup["status"] == "accepted", followup
                memories = (await call("get_npc_memory", RECIPIENT, {"npcId": RECIPIENT}))["value"][
                    "memories"
                ]
                assert sum(row.get("receivedEventId") == event_id for row in memories) == 1
                updated = await call("get_relationship", RECIPIENT, {"targetActorId": SENDER})
                assert updated["value"]["relationship"]["trust"] == min(100, original_trust + 4)
                game = app.state.store.load(bridge.case, session)
                for viewer in ("investigator", SENDER):
                    assert event_id not in {
                        row["eventId"] for row in game.event_page(viewer, 0)["events"]
                    }
                await bridge.consume(session, sdk)
                assert len(prompts) == 2
                version = http.get("/api/session").json()["stateVersion"]
                context = {
                    **EXAMPLE["interview"],
                    "sessionId": session,
                    "stateVersion": version,
                    "presentedEvidence": None,
                    "previousTurns": [],
                    "action": {"type": "question", "npcId": SENDER, "text": "확인해 주시겠어요?"},
                }
                response = await bridge.interview(
                    NpcPrincipal(session, SENDER), DecisionInputs(context, version)
                )
                assert response["status"] == "fallback" and response["basisRefs"] == []
                assert "statementCandidateId" not in response and "displayKind" not in response

                statements = json.loads(
                    (CONTRACTS / "examples/official-statements.json").read_text()
                )
                candidate = {**statements["statementCandidates"][0], "speakerNpcId": SENDER}
                proposed = await bridge.interview(
                    NpcPrincipal(session, SENDER),
                    DecisionInputs(context, version, statement_candidates=(candidate,)),
                )
                assert proposed["status"] == "proposed"
                assert proposed["statementCandidateId"] == candidate["candidateId"]
                assert proposed["utterance"] == candidate["canonicalText"]
                assert "displayKind" not in proposed
                # The legacy HTTP responder cannot approve a structured response.
                legacy = act("legacy", context["action"]).json()
                assert legacy["result"]["application"] == "not_sent"
                assert http.get("/api/session").json()["stateVersion"] == version

            cookie = dict(http.cookies)
    with game_execution(game_db, npc_db, grants, **options) as (app, server, bridge):
        with TestClient(app) as http:
            http.cookies.update(cookie)
            assert http.get("/api/session").json()["sessionId"] == session
            async with Client(server) as sdk:
                await bridge.consume(session, sdk)
                result = await sdk.call_tool(
                    "get_npc_memory",
                    {"sessionId": session, "npcId": RECIPIENT},
                    meta={GRANT_META_KEY: RECIPIENT},
                )
                rows = result.structured_content["outcome"]["value"]["memories"]
                assert sum(row.get("receivedEventId") == event_id for row in rows) == 1
                fresh = http.post("/api/session").json()["sessionId"]
                assert fresh != session and RuntimeStore(npc_db).load(fresh)["afterSequence"] == 0
                try:
                    await bridge.consume(session, sdk)
                except ContractError as exc:
                    assert exc.code == "SESSION_MISMATCH"
                else:
                    raise AssertionError("Replaced session was consumed")
    print("game HTTP + MCP SDK + durable NPC checkpoint integration passed")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        asyncio.run(scenario(Path(directory)))
