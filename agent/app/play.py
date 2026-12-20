"""Run the game with the A NPC runtime and the B-owned game rules."""

import argparse
import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from dataclasses import replace
from http.cookies import SimpleCookie
from pathlib import Path
from secrets import token_urlsafe

import httpx2
import uvicorn
from app.api.routes import COOKIE_NAME
from app.game.npc_share import case_fragments, share_candidates
from app.mcp.game_tools import Principal
from app.mcp.server import Grant
from mcp import Client
from pydantic_ai.models.function import FunctionModel

from agent.app.access import AccessPassword, HealthCheck
from agent.app.game_runtime import game_execution, interview_inputs, presented_scope
from agent.app.npc.autonomy import Limits
from agent.app.npc.contracts import ContractError, NpcPrincipal, meeting_target
from agent.app.npc.relationships import RelationshipSignalKind, VerifiedRelationshipSignal
from agent.app.skills.model import gemini_model

logger = logging.getLogger(__name__)


def project(game, principal, event, world):
    npc = principal.npc_id
    if game.verdict is not None:
        return None
    action = event["payload"].get("action", {})
    recipient = meeting_target(event)
    if recipient is not None and recipient != npc:
        return None
    if event["type"] == "information_shared" or recipient is not None:
        # Social judgment uses the received event, without a new player interview.
        action = {"type": "question", "npcId": npc, "text": "승인된 전달 이후의 판단"}
    elif event["type"] != "player_action_applied" or action.get("npcId") != npc:
        return None

    evidence = {row["id"]: row for row in game.evidence_views()}
    colocated = game.npc_location(npc) == game.location_id
    statements = game.statement_candidates(npc) if colocated else []
    latest = {candidate: record for record, candidate in game.latest_statement_candidates().items()}
    actions = []
    for row in statements:
        candidate = row["candidateId"]
        if row["corrects"] is None:
            actions.append({"type": "publish_statement", "statementCandidateId": candidate})
        elif row["corrects"] in latest:
            actions.append(
                {
                    "type": "correct_statement",
                    "statementCandidateId": candidate,
                    "statementId": latest[row["corrects"]],
                }
            )
    if colocated:
        actions.extend(
            {"type": "offer_evidence", "evidenceId": evidence_id}
            for evidence_id in game.offerable_evidence(npc)
        )
    offered = share_candidates(game, npc, event["eventId"], case_fragments)
    shares = tuple(
        row for row in offered if game.npc_location(npc) == game.npc_location(row["recipientNpcId"])
    )
    if recipient is not None:
        destination = event["locationId"]
        requester = event["payload"]["npcId"]
        actions = (
            [{"type": "move", "locationId": destination}]
            if game.npc_location(npc) != destination and game.npc_location(requester) == destination
            else []
        )
        shares, statements = (), []
    elif event["type"] == "player_action_applied" and event["causationEventId"] is None:
        elsewhere = {row["recipientNpcId"] for row in offered} - {
            row["recipientNpcId"] for row in shares
        }
        actions.extend(
            {"type": "request_meeting", "targetNpcId": other} for other in sorted(elsewhere)
        )
    context = {
        "caseId": game.case.case_id,
        "caseVersion": game.case.case_version,
        "sessionId": game.session_id,
        "npcId": npc,
        "requestId": event["requestId"] or event["eventId"],
        "stateVersion": game.state_version,
        "locationId": game.npc_location(npc),
        "gameMinute": game.game_minute,
        "action": action,
        "previousTurns": [],
        "presentedEvidence": presented_scope(game, npc, evidence.get(action.get("evidenceId"))),
        "statementCandidates": statements,
    }
    return replace(interview_inputs(context), shares=shares, actions=tuple(actions))


def effects(event):
    if event["type"] == "player_action_applied":
        payload = event["payload"]
        action = payload["action"]
        promise_id = payload.get("fulfilledPromiseEventId")
        if action["type"] == "present_evidence" and promise_id is not None:
            return [], (
                VerifiedRelationshipSignal(
                    action["npcId"], "investigator", RelationshipSignalKind.PROMISE_KEPT, promise_id
                ),
            )
    if event["type"] != "information_shared":
        return [], ()
    payload = event["payload"]
    source = payload["originSourceRef"]
    if source["type"] != "evidence":
        return [], ()
    occurrence = f"{source['type']}/{source['id']}/{payload['fragmentId']}"
    return [], (
        VerifiedRelationshipSignal(
            payload["recipientNpcId"],
            payload["senderNpcId"],
            RelationshipSignalKind.HELPFUL_SHARE,
            occurrence,
        ),
    )


def install_lifecycle(app, server, bridge, grants):
    """Schedule committed work on the same loop as the structured HTTP responder."""
    sessions = {}
    wake = asyncio.Event()
    lifespan = app.router.lifespan_context

    @app.middleware("http")
    async def observe_session(request, next_handler):
        response = await next_handler(request)
        if request.url.path.startswith("/api/"):
            cookies = SimpleCookie()
            cookies.load(response.headers.get("set-cookie", ""))
            cookie = cookies.get(COOKIE_NAME)
            session = cookie.value if cookie else request.cookies.get(COOKIE_NAME)
            if session and bridge._active(session) and session not in sessions:
                scopes = {
                    token_urlsafe(32): Grant(session, Principal.npc(npc.id))
                    for npc in bridge.case.residents
                }
                scopes[token_urlsafe(32)] = Grant(session, Principal.investigator())
                sessions[session] = tuple(scopes)
                grants.update(scopes)
            wake.set()
        return response

    async def worker(sdk):
        failures = {}
        clock = asyncio.get_running_loop().time
        while True:
            for session, tokens in tuple(sessions.items()):
                attempts, retry_at = failures.get(session, (0, 0))
                if clock() < retry_at:
                    continue
                try:
                    if not bridge._active(session):
                        del sessions[session]
                        failures.pop(session, None)
                        for token in tokens:
                            grants.pop(token, None)
                        continue
                    game = bridge._reader.load(bridge.case, session)
                    if game and game.latest_sequence > bridge._store.load(session)["afterSequence"]:
                        await bridge.consume(session, sdk)
                    for npc in bridge.case.residents:
                        if bridge._store.pending(session, npc.id):
                            await bridge.poll(NpcPrincipal(session, npc.id), sdk)
                except Exception as exc:  # noqa: BLE001 - isolate the failed session; let cancellation propagate
                    delay = min(30, 2 ** min(attempts, 5))
                    failures[session] = (attempts + 1, clock() + delay)
                    if not attempts and not (
                        isinstance(exc, ContractError) and exc.code == "SESSION_MISMATCH"
                    ):
                        logger.warning(
                            "npc.lifecycle failure=%s retry_in=%ss", type(exc).__name__, delay
                        )
                else:
                    failures.pop(session, None)
            with suppress(TimeoutError):
                await asyncio.wait_for(wake.wait(), 1)
            wake.clear()

    @asynccontextmanager
    async def running(application):
        async with lifespan(application), Client(server) as sdk:
            task = asyncio.create_task(worker(sdk))
            try:
                yield
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    app.router.lifespan_context = running


@asynccontextmanager
async def product_app(game_db, npc_db, model, *, limits=Limits()):
    grants = {}
    with game_execution(
        game_db,
        npc_db,
        grants,
        model=model,
        project=project,
        related=lambda _: (),
        effects=effects,
        fragments=case_fragments,
        limits=limits,
        structured_interviews=True,
    ) as (app, server, bridge):
        if limits.server_requests is not None:
            used = bridge._store.model_requests_used()
            logger.info(
                "npc.model_budget used=%d limit=%d remaining=%d",
                used,
                limits.server_requests,
                max(0, limits.server_requests - used),
            )
        install_lifecycle(app, server, bridge, grants)
        yield app, server, bridge, grants


async def run(args):
    key = os.environ.get("GEMINI_API_KEY") if args.live_gemini else None
    if args.live_gemini and not key:
        raise SystemExit("GEMINI_API_KEY is required with --live-gemini")
    password = os.environ.get("ACCESS_PASSWORD") if args.require_access_password else None
    if args.require_access_password and not password:
        raise SystemExit("ACCESS_PASSWORD is required with --require-access-password")

    def offline(*_):
        raise AssertionError("Offline execution must not request a model")

    args.npc_db.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    async with httpx2.AsyncClient() as client:
        model = gemini_model(key, client) if key else FunctionModel(offline)
        limits = Limits(
            session_requests=args.session_requests if key else Limits.session_requests,
            skill_requests=Limits.skill_requests if key else 0,
            server_requests=args.server_requests,
        )
        async with product_app(args.game_db, args.npc_db, model, limits=limits) as (app, *_):
            if password:
                app = AccessPassword(app, password)
            app = HealthCheck(app)
            await uvicorn.Server(uvicorn.Config(app, host=args.host, port=args.port)).serve()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-db", type=Path, required=True)
    parser.add_argument("--npc-db", type=Path, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3000)
    parser.add_argument("--session-requests", type=int, default=40)
    parser.add_argument(
        "--server-requests",
        type=int,
        help="Maximum model request attempts across sessions in the NPC database (default: unlimited)",
    )
    parser.add_argument("--live-gemini", action="store_true")
    parser.add_argument(
        "--require-access-password",
        action="store_true",
        help="Require the ACCESS_PASSWORD environment variable as an HTTP Basic shared password",
    )
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
