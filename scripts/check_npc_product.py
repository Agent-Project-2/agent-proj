"""Exercise the product composition with actual CASE 01 data and a fixed model."""

import asyncio
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "game/server")]

import httpx2  # noqa: E402
from app.game.npc_share import case_fragments  # noqa: E402
from app.mcp.server import GRANT_META_KEY  # noqa: E402
from mcp import Client  # noqa: E402
from pydantic_ai.messages import ModelResponse, ToolCallPart, UserPromptPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

from agent.app.game_runtime import presented_scope  # noqa: E402
from agent.app.play import product_app  # noqa: E402


async def scenario(root):
    prompts = []
    seen_followup = asyncio.Event()
    slow_model = asyncio.Event()

    async def model(messages, info):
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
            tool = "load_capability"
            skill = (
                "social-decision" if prompt["task"] == "npc_event_action" else "interview-judgment"
            )
            args = {"id": skill}
        elif prompt["task"] == "npc_event_action":
            selection = None
            if prompt["received_sources"]:
                seen_followup.set()
            for row in prompt["candidates"]:
                choice = row.get("candidate", {})
                if (
                    choice.get("sourceRef", {}).get("id") == "E04"
                    and choice.get("recipientNpcId") == "seonwoo"
                ):
                    selection = row["number"]
                    break
                if (
                    choice.get("type") == "offer_evidence"
                    and (prompt["player_action"] or {}).get("text") == "자료"
                ):
                    selection = selection or row["number"]
            tool, args = "submit_judgment", {"candidate": selection, "grounds": []}
        else:
            text = prompt["player_action"].get("text", "")
            if text == "지연":
                slow_model.set()
                await asyncio.sleep(30)
            if text == "장애":
                return ModelResponse(parts=[ToolCallPart("submit_judgment", {"invalid": True})])
            args = {"purpose": "answer", "grounds": []}
            if prompt["player_action"]["type"] == "present_evidence" or text == "정정":
                args["statement_candidate"] = next(
                    row["number"]
                    for row in prompt["statement_candidates"]
                    if (
                        bool(row["corrects"])
                        if text == "정정"
                        else "가지 않았다" in row["canonicalText"]
                    )
                )
            tool = "submit_judgment"
        return ModelResponse(parts=[ToolCallPart(tool, args)])

    async with product_app(root / "game.db", root / "npc.db", FunctionModel(model)) as (
        app,
        server,
        bridge,
        grants,
    ):
        async with (
            app.router.lifespan_context(app),
            httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app), base_url="http://game.test"
            ) as http,
            Client(server) as sdk,
        ):
            session = (await http.get("/api/session")).json()["sessionId"]
            assert len(grants) == 5

            async def act(request, action):
                result = await http.post(
                    "/api/actions",
                    json={
                        "sessionId": session,
                        "requestId": request,
                        "action": action,
                    },
                )
                return result.json()["result"]

            async def call(name, actor, **fields):
                token = next(
                    token
                    for token, grant in grants.items()
                    if grant.session_id == session
                    and (
                        (actor == "investigator" and grant.principal.role == actor)
                        or grant.principal.npc_id == actor
                    )
                )
                result = await sdk.call_tool(
                    name, {"sessionId": session, **fields}, meta={GRANT_META_KEY: token}
                )
                return result.structured_content["outcome"]

            async def wait_for(predicate):
                async with asyncio.timeout(10):
                    while not predicate():
                        await asyncio.sleep(0.03)

            def game():
                return bridge._reader.load(bridge.case, session)

            def quiet():
                return bridge._store.load(session)["afterSequence"] == game().latest_sequence

            for place in ("clinic", "archive"):
                assert (await act(place, {"type": "travel", "locationId": place}))[
                    "status"
                ] == "accepted"
            assert (await act("call", {"type": "inspect", "objectId": "call"}))[
                "status"
            ] == "accepted"
            assert (await act("cafe", {"type": "travel", "locationId": "cafe"}))[
                "status"
            ] == "accepted"
            await wait_for(quiet)
            assert not prompts
            assert (await call("get_accessible_evidence", "investigator", evidenceId="E04"))[
                "kind"
            ] == "ok"
            assert (await call("get_npc_memory", "investigator", npcId="haewon"))["error"][
                "code"
            ] == "FORBIDDEN"
            assert (await call("get_npc_memory", "haewon", npcId="seonwoo"))["error"][
                "code"
            ] == "FORBIDDEN"
            cause = game().event_page("seonwoo", 0)["events"][-1]["eventId"]
            move = await call(
                "request_npc_action",
                "seonwoo",
                requestId="move-test",
                causationEventId=cause,
                action={"type": "move", "locationId": "cafe"},
            )
            assert move["value"]["status"] == "accepted"
            assert (await call("get_action_result", "seonwoo", requestId="move-test"))["value"][
                "status"
            ] == "found"

            presented = await act(
                "present", {"type": "present_evidence", "npcId": "haewon", "evidenceId": "E04"}
            )
            assert presented["displayKind"] == "testimony", presented
            await asyncio.wait_for(seen_followup.wait(), 12)
            await wait_for(quiet)
            memory = await call("get_npc_memory", "seonwoo", npcId="seonwoo")
            transmitted = [
                row for row in memory["value"]["memories"] if row["kind"] == "transmitted"
            ]
            assert any(row["originSourceRef"]["id"] == "E04" for row in transmitted)
            assert (await call("get_relationship", "seonwoo", targetActorId="haewon"))[
                "kind"
            ] == "ok"
            for npc, ids in (
                ("haewon", {"e09-protection"}),
                ("seonwoo", {"e09-identity", "e09-protection"}),
            ):
                actual = {
                    row["candidate"]["fragmentId"]
                    for row in case_fragments(game(), npc, "")
                    if row["candidate"]["sourceRef"]["id"] == "E09"
                }
                assert actual == ids

            e09 = game().case.evidence["E09"]
            projection = {"id": "E09", "detail": e09["detail"]}
            assert (
                presented_scope(game(), "haewon", projection)["detail"]
                == e09["fragments"]["e09-protection"]
            )
            assert presented_scope(game(), "seonwoo", projection)["detail"] == e09["detail"]
            denied = await call(
                "request_npc_action",
                "seonwoo",
                requestId="denied-offer",
                causationEventId=cause,
                action={"type": "offer_evidence", "evidenceId": "E08"},
            )
            assert denied["value"]["error"]["code"] == "UNAVAILABLE"

            corrected = await act(
                "correct", {"type": "question", "npcId": "haewon", "text": "정정"}
            )
            assert corrected["displayKind"] == "testimony", corrected
            assert (
                game().official_statements()[-1]["correctsStatementId"] == presented["statementId"]
            )
            await wait_for(quiet)

            for index in range(2):
                question = {"type": "question", "npcId": "haewon", "text": "자료"}
                result = await act(f"offer-{index}", question)
                assert result["status"] == "accepted", result
                expected = {"E08", "E15"} if index else {"E08"}
                await wait_for(lambda: expected <= {row["id"] for row in game().evidence_views()})
                await wait_for(quiet)

            before = game().public_state()
            notice = await act("fallback", {"type": "question", "npcId": "haewon", "text": "장애"})
            assert notice["displayKind"] == "notice" and "statementId" not in notice
            assert before == game().public_state()
            deadline = asyncio.get_running_loop().time()
            delayed = asyncio.create_task(
                act("slow", {"type": "question", "npcId": "haewon", "text": "지연"})
            )
            await asyncio.wait_for(slow_model.wait(), 3)
            # The B MCP server takes its SQLite write lock even for this read.
            readable = await asyncio.wait_for(call("get_world_state", "haewon"), 2)
            assert readable["kind"] == "ok" and not delayed.done()
            response = await delayed
            assert (
                response.get("displayKind") == "notice" or response.get("application") == "not_sent"
            )
            assert asyncio.get_running_loop().time() - deadline < 6
            assert before == game().public_state()

            fresh = (await http.post("/api/session")).json()["sessionId"]
            assert fresh != session and game() is None
            assert (await http.get("/api/session")).json()["sessionId"] == fresh
    print("product HTTP / SDK / CASE 01 / SQLite integration passed")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        asyncio.run(scenario(Path(directory)))
