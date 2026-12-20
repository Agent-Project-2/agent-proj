"""Exercise the product composition with actual CASE 01 data and a fixed model."""

import asyncio
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "game/server")]

import httpx2  # noqa: E402
from app.game.npc_share import case_fragments  # noqa: E402
from app.mcp.server import GRANT_META_KEY  # noqa: E402
from mcp import Client  # noqa: E402
from pydantic_ai.messages import ModelResponse, ToolCallPart, UserPromptPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

from agent.app.game_runtime import presented_scope  # noqa: E402
from agent.app.npc.autonomy import Limits  # noqa: E402
from agent.app.npc.contracts import NpcPrincipal  # noqa: E402
from agent.app.play import product_app  # noqa: E402


async def scenario(root):
    prompts = []
    seen_followup = asyncio.Event()
    slow_model = asyncio.Event()
    ending_started = asyncio.Event()
    release_ending = asyncio.Event()
    ending_failure = None
    ending_prompts = []
    meeting_choices = iter((False, True))
    meeting_receivers = []
    recovered_errors = []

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
        loaded = any(entry.active for entry in info.model_request_parameters.deferred_capabilities)
        if not loaded:
            tool = "load_capability"
            skill = (
                "social-decision" if prompt["task"] == "npc_event_action" else "interview-judgment"
            )
            args = {"id": skill}
        elif prompt["task"] == "final_reaction_after_verdict":
            ending_prompts.append(prompt)
            ending_started.set()
            await release_ending.wait()
            if ending_failure == "error":
                raise OSError("fixed model failure")
            if ending_failure == "timeout":
                await asyncio.sleep(30)
            if ending_failure == "invalid":
                return ModelResponse(parts=[ToolCallPart("submit_judgment", {"invalid": True})])
            has_transfer = any(
                row["kind"] == "transmitted" and row.get("origin", {}).get("id") == "E04"
                for row in prompt["sources"]
            )
            material = next(
                (
                    row
                    for row in prompt["expression_materials"]
                    if (has_transfer and row["focus"] == "meaning")
                    or row.get("action") == "persuade"
                ),
                None,
            )
            tool, args = "submit_judgment", {"purpose": "reflect", "grounds": []}
            if material:
                args["expression_plan"] = {"material": material["id"], "focus": material["focus"]}
        elif prompt["task"] == "npc_event_action":
            selection = None
            if prompt["received_sources"]:
                seen_followup.set()
            if prompt.get("meeting_request"):
                meeting_receivers.append(prompt["meeting_request"]["requesterNpcId"])
                assert len(prompt["candidates"]) == 1
                selection = 1 if next(meeting_choices) else None
            for row in prompt["candidates"]:
                choice = row.get("candidate", {})
                if (
                    choice.get("sourceRef", {}).get("id") == "E04"
                    and choice.get("recipientNpcId") == "seonwoo"
                ):
                    selection = row["number"]
                    break
                if choice.get("type") == "offer_evidence" and (prompt["player_action"] or {}).get(
                    "text"
                ) in {"자료", choice["evidenceId"]}:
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
            if text == "공개 진술에서 확인된 내용은 무엇인가요?":
                source = next(
                    row
                    for row in reversed(prompt["sources"])
                    if row["kind"] == "visible_statement" and row.get("publicExcerptAvailable")
                )
                args.update(
                    question_intent="fact",
                    grounds=[{"source": source["number"], "relation": "supports"}],
                    public_excerpt=source["number"],
                )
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
        consume = bridge.consume

        async def fail_once(*args):
            if not recovered_errors:
                recovered_errors.append(True)
                raise KeyError("private test detail")
            return await consume(*args)

        bridge.consume = fail_once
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
            invite_cause = next(
                row["eventId"]
                for row in reversed(game().event_page("haewon", 0)["events"])
                if row["causationEventId"] is None
            )
            origin = game().npc_location("seonwoo")
            assert origin != "cafe"
            for suffix in ("hold", "accept"):
                request = await call(
                    "request_npc_action",
                    "haewon",
                    requestId=f"meeting-{suffix}",
                    causationEventId=invite_cause,
                    action={"type": "request_meeting", "targetNpcId": "seonwoo"},
                )
                receipt = request["value"]
                assert receipt["status"] == "accepted"
                assert game().npc_location("seonwoo") == origin
                await wait_for(lambda: len(meeting_receivers) >= (1 if suffix == "hold" else 2))
                if suffix == "hold":
                    await wait_for(quiet)
                    assert game().npc_location("seonwoo") == origin
                else:
                    await wait_for(lambda: game().npc_location("seonwoo") == "cafe")
                    approved = game().event_page("seonwoo", 0)["events"]
                    assert any(
                        row["causationEventId"] == receipt["eventId"]
                        and row["payload"].get("action", {}).get("type") == "move"
                        for row in approved
                    )
            assert meeting_receivers == ["haewon", "haewon"]
            assert recovered_errors == [True]
            await wait_for(quiet)
            presented = (
                await call(
                    "present_evidence",
                    "investigator",
                    requestId="present",
                    npcId="haewon",
                    evidenceId="E04",
                )
            )["value"]
            replay = await call(
                "present_evidence",
                "investigator",
                requestId="present",
                npcId="haewon",
                evidenceId="E04",
            )
            assert (
                replay["value"]["replayed"]
                and replay["value"]["statementId"] == presented["statementId"]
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

            count = len(game().official_statements())
            answer = await act(
                "read-public-statement",
                {
                    "type": "question",
                    "npcId": "haewon",
                    "text": "공개 진술에서 확인된 내용은 무엇인가요?",
                },
            )
            assert answer["displayKind"] == "dialogue", answer
            assert game().official_statements()[-1]["text"] in answer["message"]
            assert len(game().official_statements()) == count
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

            async def interview_seonwoo(action):
                location = game().npc_location("seonwoo")
                if game().location_id != location:
                    assert (await act("go-seonwoo", {"type": "travel", "locationId": location}))[
                        "status"
                    ] == "accepted"
                reply = await act(
                    "ask-seonwoo",
                    {"type": action, "npcId": "seonwoo", "text": "ENDING_PRIVATE_INPUT"},
                )
                assert reply["status"] == "accepted", reply

            async def submit_report():
                report = await act("report", {"type": "submit_deduction", "claims": []})
                assert report["status"] == "accepted", report
                assert report["verdict"]["ending"] == "incomplete"
                return report["verdict"]

            async def reactions():
                response = await http.post("/api/deduction/reactions", json={"sessionId": session})
                assert response.status_code == 200, response.text
                return response.json()

            async def check_saved(verdict, result, public_state):
                saved = (await http.get("/api/deduction")).json()
                assert saved["verdict"] == {**verdict, "reactionStatus": result["reactionStatus"]}
                assert saved["reactions"] == result["reactions"]
                assert game().public_state() == public_state

            await interview_seonwoo("question")
            question_prompt = next(
                prompt
                for prompt in reversed(prompts)
                if (prompt.get("player_action") or {}).get("text") == "ENDING_PRIVATE_INPUT"
            )
            assert {
                row["origin"]["id"]
                for row in question_prompt["sources"]
                if row["kind"] == "visible_statement"
            } == set(game().latest_statement_candidates())
            verdict = await submit_report()
            public_state = game().public_state()
            pending = asyncio.create_task(reactions())
            await asyncio.wait_for(ending_started.wait(), 3)
            duplicate = asyncio.create_task(reactions())
            assert (await asyncio.wait_for(call("get_world_state", "seonwoo"), 2))["kind"] == "ok"
            assert not pending.done()
            release_ending.set()
            first, second = await asyncio.gather(pending, duplicate)
            assert first == second == await reactions()
            assert first["reactionStatus"] == "generated", first
            assert len(ending_prompts) == 2
            assert sum(p.get("task") == "final_reaction_after_verdict" for p in prompts) == 4
            await check_saved(verdict, first, public_state)
            transferred = ending_prompts[-1]
            assert any(
                row["kind"] == "transmitted" and row.get("origin", {}).get("id") == "E04"
                for row in transferred["sources"]
            )
            assert transferred["investigation_actions"]["question"] == 1
            assert {
                row["origin"]["id"]
                for row in transferred["sources"]
                if row["kind"] == "visible_statement"
            } == {row["statementId"] for row in game().official_statements()}
            assert "ENDING_PRIVATE_INPUT" not in json.dumps(ending_prompts)
            assert not any("verdictId" in p or "ending" in p for p in ending_prompts)

            fresh = (await http.post("/api/session")).json()["sessionId"]
            assert fresh != session and game() is None
            assert (await http.get("/api/session")).json()["sessionId"] == fresh
            session = fresh
            await interview_seonwoo("persuade")
            verdict = await submit_report()
            public_state = game().public_state()
            result = await reactions()
            assert result["reactionStatus"] == "generated", result
            assert "윤해원 씨 말" in first["reactions"][-1]["text"]
            assert "나눴던 얘기" in result["reactions"][0]["text"]
            assert first["reactions"][-1]["text"] != result["reactions"][0]["text"]
            direct = ending_prompts[-1]
            assert direct["investigation_actions"]["persuade"] == 1
            assert direct["relationships"] != transferred["relationships"]
            assert not any(
                row["kind"] == "visible_statement" or row.get("origin", {}).get("id") == "E04"
                for row in direct["sources"]
            )
            await check_saved(verdict, result, public_state)

            session = (await http.post("/api/session")).json()["sessionId"]

            async def ask_offer(npc, evidence, label):
                location = game().npc_location(npc)
                if game().location_id != location:
                    moved = await act(f"go-{label}", {"type": "travel", "locationId": location})
                    assert moved["status"] == "accepted"
                    await wait_for(quiet)
                result = await act(label, {"type": "question", "npcId": npc, "text": evidence})
                assert result["status"] == "accepted", result

            def evidence_detail(evidence_id):
                return next(
                    (row["detail"] for row in game().evidence_views() if row["id"] == evidence_id),
                    "",
                )

            fragments = game().case.evidence["E09"]["fragments"]
            await ask_offer("seonwoo", "E09", "first-fragment")
            await wait_for(lambda: evidence_detail("E09") == fragments["e09-protection"])
            await wait_for(quiet)
            assert "E09" in game().offerable_evidence("seonwoo")
            await ask_offer("seonwoo", "보류", "withhold-fragment")
            await wait_for(quiet)
            assert evidence_detail("E09") == fragments["e09-protection"]
            await ask_offer("seonwoo", "E09", "second-fragment")
            await wait_for(lambda: fragments["e09-identity"] in evidence_detail("E09"))
            await wait_for(quiet)
            assert sum(row["id"] == "E09" for row in game().evidence_views()) == 1
            for npc, evidence in (("yeojin", "E13"), ("taeseok", "E14"), ("seonwoo", "E16")):
                await ask_offer(npc, evidence, f"offer-{evidence}")
                await wait_for(lambda: evidence_detail(evidence))
                await wait_for(quiet)
                approved = next(
                    row
                    for row in reversed(game().event_page(npc, 0, 200)["events"])
                    if row["payload"].get("action", {}).get("evidenceId") == evidence
                )
                assert approved["visibility"] == {"kind": "npc", "npcIds": [npc]}

            for ending_failure, expected_stage, expected_reason, responses in (
                ("error", "judgment_submission", "model_error", 1),
                ("invalid", "output_validation", "invalid_judgment", 2),
                ("timeout", "judgment_submission", "timeout", 1),
            ):
                session = (await http.post("/api/session")).json()["sessionId"]
                await interview_seonwoo("question")
                verdict = await submit_report()
                public_state = game().public_state()
                await wait_for(quiet)
                used_before = bridge._store.model_requests_used()
                with TestCase().assertLogs("agent.app.game_runtime", level="INFO") as logs:
                    result = await asyncio.wait_for(reactions(), 6)
                [diagnostic] = [line for line in logs.output if "npc.ending_response" in line]
                assert (
                    f"status=fallback stage={expected_stage} reason={expected_reason}" in diagnostic
                )
                assert f"requests=2 responses={responses}" in diagnostic
                assert "loaded=interview-judgment" in diagnostic
                assert "fixed model failure" not in diagnostic
                assert float(diagnostic.rsplit("elapsed_seconds=", 1)[1]) < 5
                assert bridge._store.model_requests_used() == used_before + 2
                assert result["reactions"] == [
                    {
                        "npcId": "seonwoo",
                        "status": "fallback",
                        "text": bridge.case.deduction.endings["incomplete"]["reactionFallback"],
                    }
                ]
                count = len(prompts)
                assert await reactions() == result
                assert len(prompts) == count
                await check_saved(verdict, result, public_state)
            cookies = dict(http.cookies)

    replay_calls = []

    def unexpected(*_):
        replay_calls.append(True)
        raise OSError("Persisted reactions must not call the model")

    async with product_app(root / "game.db", root / "npc.db", FunctionModel(unexpected)) as (
        app,
        *_,
    ):
        async with (
            app.router.lifespan_context(app),
            httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app),
                base_url="http://game.test",
                cookies=cookies,
            ) as http,
        ):
            assert (
                await http.post("/api/deduction/reactions", json={"sessionId": session})
            ).json() == result
            assert not replay_calls
    print("product HTTP / SDK / CASE 01 / SQLite integration passed")


async def check_promise(root):
    trust_in_skill = []

    async def model(messages, info):
        prompt = json.loads(
            next(
                part.content
                for message in messages
                for part in message.parts
                if isinstance(part, UserPromptPart)
            )
        )
        social = prompt["task"] == "npc_event_action"
        if not any(entry.active for entry in info.model_request_parameters.deferred_capabilities):
            skill = "social-decision" if social else "interview-judgment"
            return ModelResponse(parts=[ToolCallPart("load_capability", {"id": skill})])
        if social:
            if (prompt["player_action"] or {}).get("type") == "present_evidence":
                trust_in_skill.append(
                    next(
                        r["trust"]
                        for r in prompt["relationships"]
                        if r["toActorId"] == "investigator"
                    )
                )
            args = {"candidate": None, "grounds": []}
        else:
            args = {"purpose": "answer", "grounds": []}
        return ModelResponse(parts=[ToolCallPart("submit_judgment", args)])

    paths = (root / "promise-game.db", root / "promise-npc.db")
    async with product_app(*paths, FunctionModel(model), limits=Limits(server_requests=32)) as (
        app,
        _,
        bridge,
        _,
    ):
        async with (
            app.router.lifespan_context(app),
            httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app), base_url="http://game.test"
            ) as http,
        ):
            session = (await http.get("/api/session")).json()["sessionId"]
            principal = NpcPrincipal(session, "haewon")

            async def act(request, action):
                response = await http.post(
                    "/api/actions",
                    json={"sessionId": session, "requestId": request, "action": action},
                )
                return response.json()["result"]

            def game():
                return bridge._reader.load(bridge.case, session)

            for location in ("clinic", "archive"):
                assert (await act(location, {"type": "travel", "locationId": location}))[
                    "status"
                ] == "accepted"
            assert (await act("call", {"type": "inspect", "objectId": "call"}))[
                "status"
            ] == "accepted"
            assert (await act("cafe", {"type": "travel", "locationId": "cafe"}))[
                "status"
            ] == "accepted"
            speech = {"type": "promise", "npcId": "haewon", "text": "증거를 보여 드리겠습니다."}
            plain = await act("plain", speech)
            promised = await act("promise", {**speech, "promisedEvidenceId": "E01"})
            assert plain["status"] == promised["status"] == "accepted"
            show = {"type": "present_evidence", "npcId": "haewon"}
            denied = await act("unacquired", {**show, "evidenceId": "E99"})
            assert denied["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"
            wrong = await act("unrelated", {**show, "evidenceId": "E04"})
            matched = await act("match", {**show, "evidenceId": "E01"})
            replay = await act("match", {**show, "evidenceId": "E01"})
            repeated = await act("repeated", {**show, "evidenceId": "E01"})
            assert wrong["status"] == matched["status"] == repeated["status"] == "accepted"
            assert replay["replayed"] and replay["eventId"] == matched["eventId"]
            async with asyncio.timeout(10):
                while len(trust_in_skill) < 3:
                    await asyncio.sleep(0.03)
            assert trust_in_skill == [50, 58, 58]
            events = {e["eventId"]: e for e in game().event_page("haewon", 0)["events"]}
            assert (
                events[matched["eventId"]]["payload"]["fulfilledPromiseEventId"]
                == promised["eventId"]
            )
            for result in (wrong, repeated):
                assert "fulfilledPromiseEventId" not in events[result["eventId"]]["payload"]
            checkpoint = bridge._store.load(session)
            used = bridge._store.model_requests_used()
            assert 0 < used < 32
            cookies = dict(http.cookies)

    def unexpected(*_):
        raise AssertionError("Restoring the checkpoint must not invoke the model")

    async with product_app(
        *paths, FunctionModel(unexpected), limits=Limits(server_requests=used)
    ) as (app, _, bridge, _):
        async with (
            app.router.lifespan_context(app),
            httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app),
                base_url="http://game.test",
                cookies=cookies,
            ) as http,
        ):
            assert (await http.get("/api/session")).json()["sessionId"] == session
            saved = bridge._store.load(session)
            assert saved == checkpoint and bridge._store.model_requests_used() == used
            state = bridge.runtime._restore(session, saved)
            assert (
                state.get_relationship(
                    principal, session_id=session, npc_id="haewon", target_actor_id="investigator"
                )["trust"]
                == 58
            )
            response = await http.post(
                "/api/actions",
                json={
                    "sessionId": session,
                    "requestId": "after-cap",
                    "action": {"type": "question", "npcId": "haewon", "text": "계속할까요?"},
                },
            )
            assert response.json()["result"]["displayKind"] == "notice"
            assert bridge._store.load(session) == checkpoint
            assert bridge._store.model_requests_used() == used
    print("product promise: approved fulfillment, trust 50 → 58 once, Skill and checkpoint passed")


async def check_interview_deadline(root):
    turns = []

    async def model(_, info):
        loaded = any(entry.active for entry in info.model_request_parameters.deferred_capabilities)
        turns.append(loaded)
        if loaded:
            await asyncio.sleep(10)
            raise AssertionError("Late judgment must be cancelled")
        return ModelResponse(parts=[ToolCallPart("load_capability", {"id": "interview-judgment"})])

    async with product_app(
        root / "deadline-game.db", root / "deadline-npc.db", FunctionModel(model)
    ) as (app, _, bridge, _):
        async with httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app), base_url="http://game.test"
        ) as http:
            before = (await http.get("/api/session")).json()
            session = before["sessionId"]
            notebook = (await http.get("/api/notebook")).json()

            async def act(request_id, action):
                return await http.post(
                    "/api/actions",
                    json={"sessionId": session, "requestId": request_id, "action": action},
                )

            async with bridge._lock:
                question = asyncio.create_task(
                    act(
                        "slow-question",
                        {"type": "question", "npcId": "taeseok", "text": "어제 어디 계셨나요?"},
                    )
                )
                await asyncio.sleep(0.25)
            reply = await question
            result = reply.json()["result"]
            assert turns == [False, True]
            assert reply.status_code == 200 and result.get("displayKind") == "notice", (
                reply.status_code,
                result.get("error", {}).get("code"),
            )
            assert reply.json()["state"] == before
            assert (await http.get("/api/notebook")).json() == notebook
            assert bridge._store.model_requests_used() == 2

            end = await act("end-interview", {"type": "end_interview", "npcId": "taeseok"})
            assert end.status_code == 200 and end.json()["result"]["status"] == "accepted"
            assert turns == [False, True]
    print("product interview deadline: notice, unchanged game state, and end without model passed")


async def check_free_question_public_evidence(root):
    phase = "private"
    day_question = "사건 당일 뭐하고 있었나요"
    person_question = "한지우를 아시나요"

    async def model(messages, info):
        prompt = json.loads(
            next(
                part.content
                for message in messages
                for part in message.parts
                if isinstance(part, UserPromptPart)
            )
        )
        social = prompt["task"] == "npc_event_action"
        loaded = any(entry.active for entry in info.model_request_parameters.deferred_capabilities)
        if not loaded:
            name = "load_capability"
            args = {"id": "social-decision" if social else "interview-judgment"}
        else:
            name = "submit_judgment"
            args = (
                {"candidate": None, "grounds": []}
                if social
                else {"purpose": "defer", "grounds": []}
            )
            if not social and prompt["player_action"]["type"] == "question":
                text = prompt["player_action"]["text"]
                public = {
                    row["origin"]["id"]: row["number"]
                    for row in prompt["sources"]
                    if row.get("publicExcerptAvailable")
                    and row.get("origin", {}).get("type") == "evidence"
                }
                args["question_intent"] = "fact"
                if phase in {"private", "acquired"}:
                    assert not public
                    if text == day_question:
                        args.update(
                            purpose="answer",
                            expression_plan={"material": "action-question", "focus": "exchange"},
                        )
                    else:
                        args["next_check"] = next(
                            row["number"] for row in prompt["sources"] if row["kind"] == "direct"
                        )
                elif text == day_question and "E05" in public:
                    assert "E07" not in public
                    number = public["E05"]
                    args.update(
                        question_intent=None,
                        purpose="answer",
                        grounds=[{"source": number, "relation": "supports"}],
                        expression_plan={"material": f"source-{number}", "focus": "verification"},
                    )
                    assert any(turn["question"] == day_question for turn in prompt["recent_turns"])
                elif text == person_question and "E07" in public:
                    args.update(
                        question_intent="fact" if phase == "withhold" else None,
                        purpose="defer" if phase == "withhold" else "answer",
                        grounds=[{"source": public["E07"], "relation": "context"}],
                    )
                assert "E09" not in public
        return ModelResponse(parts=[ToolCallPart(name, args)])

    async with product_app(
        root / "questions-game.db", root / "questions-npc.db", FunctionModel(model)
    ) as (app, _, bridge, _):
        async with httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app), base_url="http://game.test"
        ) as http:
            state = (await http.get("/api/session")).json()
            session = state["sessionId"]
            requests = 0

            async def act(kind, **fields):
                nonlocal requests
                requests += 1
                response = await http.post(
                    "/api/actions",
                    json={
                        "sessionId": session,
                        "requestId": f"question-path-{requests}",
                        "action": {"type": kind, **fields},
                    },
                )
                result = response.json()["result"]
                assert result["status"] == "accepted", result
                return result

            async def find_taeseok():
                game = bridge._reader.load(bridge.case, session)
                await act("travel", locationId=game.npc_location("taeseok"))

            async def ask(text):
                before = bridge._store.model_requests_used()
                with TestCase().assertLogs("agent.app.npc.autonomy", level="INFO") as logs:
                    reply = await act("question", npcId="taeseok", text=text)
                assert reply["displayKind"] == "dialogue" and "statementId" not in reply
                assert bridge._store.model_requests_used() == before + 2
                [trace] = [line for line in logs.output if "question_trace=" in line]
                assert text not in trace and "initial-taeseok" not in trace
                if phase in {"private", "acquired"} and text == day_question:
                    assert "'model_purpose': 'answer'" in trace
                    assert "'adjustment': 'no_usable_public_reply'" in trace
                    assert "'final_purpose': 'defer'" in trace
                if phase in {"private", "acquired"} and text == person_question:
                    assert "'next_check': 'unavailable'" in trace
                    assert "'final_public_refs': []" in trace
                if phase == "shown":
                    assert "'final_public_refs': [{'type': 'evidence', 'id':" in trace
                if phase == "withhold":
                    assert "'final_public_refs': []" in trace
                return reply["message"]

            await find_taeseok()
            first = await ask(day_question)
            assert first == await ask(person_question)
            assert "말씀드리기 어렵" in first
            await act("travel", locationId="clinic")
            assert (await act("inspect", objectId="duty"))["evidenceId"] == "E05"
            await act("travel", locationId="archive")
            assert (await act("inspect", objectId="old-file"))["evidenceId"] == "E07"
            assert (await act("inspect", objectId="death-inquiry"))["evidenceId"] == "E06"
            assert (await act("inspect", objectId="protection-inquiry"))["evidenceId"] == "E09"
            await find_taeseok()
            phase = "acquired"
            assert await ask(day_question) == first
            await act("present_evidence", npcId="taeseok", evidenceId="E05")
            phase = "shown"
            assert "19:45~20:15" in await ask(day_question)
            await act("present_evidence", npcId="taeseok", evidenceId="E07")
            await act("present_evidence", npcId="taeseok", evidenceId="E09")
            direction = await ask(person_question)
            assert "과거 실종 수사 기록" in direction and "대조" in direction
            assert "동일인" not in direction
            phase = "withhold"
            assert await ask(person_question) == first
            assert not bridge._reader.load(bridge.case, session).official_statements()
    print("product free questions: private, acquired, presented answer and safe next check passed")


async def check_contended_interview(root):
    social_started = asyncio.Event()
    release_social = asyncio.Event()
    follow_up_started = asyncio.Event()

    async def model(messages, info):
        prompt = json.loads(
            next(
                part.content
                for message in messages
                for part in message.parts
                if isinstance(part, UserPromptPart)
            )
        )
        social = prompt["task"] == "npc_event_action"
        loaded = any(entry.active for entry in info.model_request_parameters.deferred_capabilities)
        if not loaded:
            tool, args = (
                "load_capability",
                {"id": "social-decision" if social else "interview-judgment"},
            )
        elif social:
            option = next(
                row["number"]
                for row in prompt["candidates"]
                if row.get("candidate", {}).get("type") == "offer_evidence"
            )
            social_started.set()
            await release_social.wait()
            tool, args = "submit_judgment", {"candidate": option, "grounds": []}
        else:
            tool, args = "submit_judgment", {"purpose": "defer", "grounds": []}
        return ModelResponse(parts=[ToolCallPart(tool, args)])

    async with product_app(
        root / "contended-game.db", root / "contended-npc.db", FunctionModel(model)
    ) as (app, server, bridge, _):
        async with (
            httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app), base_url="http://game.test"
            ) as http,
            Client(server) as sdk,
        ):
            session = (await http.get("/api/session")).json()["sessionId"]

            async def act(request, action):
                return await http.post(
                    "/api/actions",
                    json={"sessionId": session, "requestId": request, "action": action},
                )

            game = bridge._reader.load(bridge.case, session)
            travel = await act("go", {"type": "travel", "locationId": game.npc_location("taeseok")})
            assert travel.json()["result"]["status"] == "accepted"
            action = {"type": "question", "npcId": "taeseok", "text": "확인할 자료가 있나요?"}
            first = await act("first", action)
            assert first.json()["result"]["status"] == "accepted"

            original = bridge.interview

            async def observe(*args, **kwargs):
                follow_up_started.set()
                return await original(*args, **kwargs)

            bridge.interview = observe
            async with asyncio.timeout(5), asyncio.TaskGroup() as tasks:
                background = tasks.create_task(bridge.consume(session, sdk))
                await social_started.wait()
                with TestCase().assertLogs("agent.app.game_runtime", level="INFO") as logs:
                    follow_up = tasks.create_task(act("follow-up", action))
                    await follow_up_started.wait()
                    release_social.set()
                    response = await follow_up
                assert response.status_code == 503
                assert response.json()["result"]["error"]["code"] == "RESPONSE_UNAVAILABLE"
                assert any("reason=STALE_STATE" in line for line in logs.output)
                assert any(row["status"] == "accepted" for row in await background)
            assert bridge._store.model_requests_used() == 4
            assert (await act("retry", action)).json()["result"]["status"] == "accepted"
    print(
        "product contended interview: social write approved, stale follow-up rejected before model"
    )


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        asyncio.run(scenario(Path(directory)))
        asyncio.run(check_promise(Path(directory)))
        asyncio.run(check_interview_deadline(Path(directory)))
        asyncio.run(check_free_question_public_evidence(Path(directory)))
        asyncio.run(check_contended_interview(Path(directory)))
