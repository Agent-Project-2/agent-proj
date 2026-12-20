"""A-side composition of the game HTTP/MCP entry points and the NPC runtime."""

import asyncio
import logging
from collections.abc import Callable, Sequence
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from pathlib import Path

from anyio import from_thread
from app.game.case_data import load_case
from app.game.ending import public_verdict
from app.game.npc_share import FragmentSource, no_fragments, request_share, share_candidates
from app.game.session import GameSession
from app.game.store import SessionStore
from app.main import create_app
from app.mcp.game_tools import Principal
from app.mcp.server import GRANT_META_KEY, Grant, create_server
from pydantic_ai.models import Model

from agent.app.mcp.game_client import GameClient
from agent.app.mcp.npc_tools import NpcTools
from agent.app.npc.autonomy import (
    INTERVIEW_DEADLINE_SECONDS,
    DecisionInputs,
    EventEffects,
    Limits,
    NpcRuntime,
)
from agent.app.npc.contracts import ContractError, Contracts, NpcPrincipal, Record
from agent.app.npc.interrogation import ObservedAction, analyze_action
from agent.app.npc.interrogation_host import SAFE_UTTERANCE
from agent.app.npc.runtime_store import RuntimeStore
from agent.app.npc.state import NpcSession
from agent.app.skills.ending import fallback_ending
from agent.app.skills.runtime import INTERVIEW_SKILL, Judgment

type GameProjection = Callable[
    [GameSession, NpcPrincipal, Record, Record | None], DecisionInputs | None
]

logger = logging.getLogger(__name__)
# Give the outer HTTP/MCP responder time to receive a safe reply.
RESPONDER_RETURN_MARGIN_SECONDS = 0.15


class GameNpcBridge:
    """Use one NPC checkpoint per session across both authenticated game transports."""

    def __init__(
        self,
        *,
        reader: SessionStore,
        store: RuntimeStore,
        model: Model,
        project: GameProjection,
        related: Callable[[Record], Sequence[str]],
        effects: EventEffects,
        fragments: FragmentSource,
        grants: dict[str, Grant],
        limits: Limits,
    ):
        self.case = load_case("case-01")
        self._reader, self._store, self._fragments = reader, store, fragments
        self._contracts = Contracts()
        self._lock = asyncio.Lock()
        self._clients: dict[NpcPrincipal, GameClient] = {}
        self._project, self._grants = project, grants
        self.runtime = NpcRuntime(
            case_version=self.case.case_version,
            store=store,
            contracts=self._contracts,
            model=model,
            client=self._client,
            project=self._decision_inputs,
            related=related,
            effects=effects,
            limits=limits,
            session_active=self._active,
        )

    def _client(self, principal: NpcPrincipal) -> GameClient:
        if principal not in self._clients:
            raise ContractError("FORBIDDEN", "NPC에 발급된 MCP 권한이 없습니다.")
        return self._clients[principal]

    def _decision_inputs(self, principal: NpcPrincipal, event: Record, world: Record | None):
        game = self._reader.load(self.case, principal.session_id)
        if game is None or game.verdict is not None:
            return None
        inputs = self._project(game, principal, event, world)
        if inputs is None:
            return None
        allowed = share_candidates(game, principal.npc_id, event["eventId"], self._fragments)
        return replace(
            inputs,
            shares=tuple(row for row in inputs.shares if row in allowed),
        )

    def _active(self, session_id: str) -> bool:
        return self._reader.is_active(self.case, session_id)

    def initialize(self, request: Record) -> Record:
        # HTTP invokes initialization while the new game session is still inactive.
        return self.runtime.initialize(request)

    def _activate(self, session_id: str) -> None:
        if not self._active(session_id):
            raise ContractError("SESSION_MISMATCH", "An active game session is required")
        request = {
            "sessionId": session_id,
            "caseId": self.case.case_id,
            "caseVersion": self.case.case_version,
        }
        self.runtime.activate(request, {"status": "initialized", **request})

    def npc_tool_handler(self, principal: Principal, game: GameSession, call: Record) -> Record:
        """Synchronous callback under B's store transaction. No nested MCP or model call."""
        name = call["name"]
        if principal.role != "npc" or game.case.resident(principal.npc_id) is None:
            return self._contracts.mcp_result(
                name,
                {
                    "kind": "error",
                    "error": {"code": "FORBIDDEN", "message": "NPC 권한이 필요합니다."},
                },
            )
        owner = NpcPrincipal(game.session_id, principal.npc_id)
        try:
            checkpoint = self._store.load(game.session_id)
            state = NpcSession.restore(
                checkpoint["snapshot"],
                session_id=game.session_id,
                case_version=game.case.case_version,
                contracts=self._contracts,
            )
        except ContractError as exc:
            return self._contracts.mcp_result(name, {"kind": "error", "error": exc.payload})

        def candidates(caller, cause_id):
            if caller != owner:
                return []
            return share_candidates(game, owner.npc_id, cause_id, self._fragments)

        def submit(caller, arguments, may_share):
            if caller != owner:
                raise PermissionError("NPC tool principal changed")
            return request_share(
                game, owner.npc_id, arguments, may_share, fragments=self._fragments
            )

        return NpcTools(
            state, share_candidates=candidates, request_share=submit, contracts=self._contracts
        ).call_npc_tool(owner, call)

    async def _page(self, session_id: str, request: Record) -> Record:
        game = self._reader.load(self.case, session_id)
        if game is None:
            raise ContractError("SESSION_MISMATCH", "The game session was replaced")
        after, limit = request["afterSequence"], request["limit"]
        pages = [game.event_page(npc.id, after, limit) for npc in self.case.residents]
        scanned = min(page["scannedThroughSequence"] for page in pages)
        indexed = {
            row["sequence"]: row
            for page in pages
            for row in page["events"]
            if row["sequence"] <= scanned
        }
        sequences = sorted(indexed)[:limit]
        if len(indexed) > limit:
            scanned = sequences[-1]
        return {
            "events": [indexed[sequence] for sequence in sequences],
            "lastDeliveredSequence": sequences[-1] if sequences else None,
            "scannedThroughSequence": scanned,
            "latestSequence": game.latest_sequence,
            "hasMore": scanned < game.latest_sequence,
        }

    async def consume(self, session_id: str, sdk_client) -> list[Record]:
        """Advance one committed event page outside the HTTP/MCP store transactions."""
        async with self._lock:
            self._activate(session_id)
            self._clients = self._bind_clients(session_id, sdk_client)
            try:
                return await self.runtime.consume(session_id, self._page)
            finally:
                self._clients.clear()

    async def poll(self, principal: NpcPrincipal, sdk_client) -> Record | None:
        async with self._lock:
            self._activate(principal.session_id)
            self._clients = self._bind_clients(principal.session_id, sdk_client)
            try:
                return await self.runtime.poll(principal)
            finally:
                self._clients.clear()

    def _bind_clients(self, session_id, sdk_client):
        clients = {}
        for token, grant in self._grants.items():
            principal = grant.principal
            if (
                grant.session_id != session_id
                or principal.role != "npc"
                or self.case.resident(principal.npc_id) is None
            ):
                continue

            async def transport(name, arguments, credential=token):
                return await sdk_client.call_tool(
                    name, arguments, meta={GRANT_META_KEY: credential}
                )

            owner = NpcPrincipal(session_id, principal.npc_id)
            clients[owner] = GameClient(
                session_id=session_id,
                actor_id=principal.npc_id,
                npc=True,
                transport=transport,
                authorize=lambda _, args: self._active(args["sessionId"]),
                contracts=self._contracts,
                store=self._store,
            )
        return clients

    async def interview(
        self,
        principal: NpcPrincipal,
        inputs: DecisionInputs,
        *,
        observations: Sequence[ObservedAction] = (),
    ) -> Record | None:
        """Structured responder for a trusted host outside its write transaction."""
        loop = asyncio.get_running_loop()
        started = loop.time()
        deadline = started + INTERVIEW_DEADLINE_SECONDS - RESPONDER_RETURN_MARGIN_SECONDS
        self._contracts.validate("agent", "InterviewContext", inputs.interview)
        if (inputs.interview["sessionId"], inputs.interview["npcId"]) != (
            principal.session_id,
            principal.npc_id,
        ):
            raise ContractError("FORBIDDEN", "면담 주체가 일치하지 않습니다.")
        signals = analyze_action(inputs.interview, observations)
        focus = (
            ({"type": "evidence", "id": signals.presented_evidence_id},)
            if signals.presented_evidence_id
            else None
        )
        lock_started = loop.time()
        lock_acquired = return_started = None
        reply = None
        reason = None
        try:
            async with asyncio.timeout_at(deadline), self._lock:
                lock_acquired = loop.time()
                self._activate(principal.session_id)
                game = self._reader.load(self.case, principal.session_id)
                if game is None:
                    return None
                if inputs.interview["stateVersion"] != game.state_version:
                    raise ContractError("STALE_STATE", "최신 공개 면담 상태가 필요합니다.")
                if (
                    inputs.interview["locationId"] != game.location_id
                    or game.npc_location(principal.npc_id) != game.location_id
                ):
                    raise ContractError("NOT_HERE", "NPC와 현재 같은 장소에 있어야 합니다.")
                if inputs.interview["presentedEvidence"] is not None and (
                    inputs.interview["presentedEvidence"] not in game.evidence_views()
                ):
                    raise ContractError(
                        "EVIDENCE_NOT_ACQUIRED", "확보한 증거만 제시할 수 있습니다."
                    )
                scoped = presented_scope(
                    game, principal.npc_id, inputs.interview["presentedEvidence"]
                )
                inputs = replace(
                    inputs, interview={**inputs.interview, "presentedEvidence": scoped}
                )
                public_statements = ()
                shared_evidence = ()
                if inputs.interview["action"]["type"] == "question":
                    latest = game.latest_statement_candidates()
                    public_statements = tuple(
                        row
                        for row in game.official_statements()
                        if row["visibility"]["kind"] == "public" and row["statementId"] in latest
                    )[-4:]
                    # Reuse only unrestricted evidence already shown to this NPC.
                    # Fragment and restricted records stay on the presentation path.
                    shown = game.presented_evidence_ids(principal.npc_id)
                    shared_evidence = tuple(
                        row
                        for row in game.evidence_views()
                        if row["id"] in shown
                        and not {"restrictedTo", "fragments"}.intersection(
                            game.case.evidence[row["id"]]
                        )
                    )[-2:]
                judgment = await self.runtime.respond_interview(
                    principal,
                    inputs,
                    focus_refs=focus,
                    deadline=deadline,
                    public_statements=public_statements,
                    shared_evidence=shared_evidence,
                )
                return_started = loop.time()
                game = self._reader.load(self.case, principal.session_id)
                if game is None:
                    return None
                if game.state_version != inputs.interview["stateVersion"]:
                    raise ContractError("STALE_STATE", "면담 중 공개 상태가 변경됐습니다.")
                if judgment is not None:
                    self._contracts.validate("agent", "InterviewResponse", judgment.value)
                    if loop.time() < deadline:
                        reply = judgment.value
        except TimeoutError:
            reason = "bridge_deadline"
        except ContractError as exc:
            logger.info(
                "npc.interview_rejected interview_request=%s reason=%s lock_wait_seconds=%.3f",
                inputs.interview["requestId"],
                exc.code,
                (lock_acquired if lock_acquired is not None else loop.time()) - lock_started,
            )
            raise
        if return_started is None:
            return_started = loop.time()
        if reply is None and self._active(principal.session_id):
            reply = {
                "sessionId": principal.session_id,
                "npcId": principal.npc_id,
                "requestId": inputs.interview["requestId"],
                "status": "fallback",
                "utterance": SAFE_UTTERANCE,
                "basisRefs": [],
                "decision": {"decision": "withhold", "reason": "unavailable"},
            }
            self._contracts.validate("agent", "InterviewResponse", reply)
        finished = loop.time()
        logger.info(
            "npc.interview_response interview_request=%s status=%s lock_wait_seconds=%.3f "
            "return_seconds=%.3f elapsed_seconds=%.3f reason=%s",
            inputs.interview["requestId"],
            reply["status"] if reply else "unavailable",
            (lock_acquired if lock_acquired is not None else return_started) - lock_started,
            finished - return_started,
            finished - started,
            reason,
        )
        return reply

    async def ending(self, request: Record) -> Record:
        """Settle a server-owned verdict on the same loop as interviews and event consumption."""
        principal = NpcPrincipal(request["sessionId"], request["npcId"])
        verdict = request["verdict"]
        loop = asyncio.get_running_loop()
        started = loop.time()
        deadline = started + INTERVIEW_DEADLINE_SECONDS - RESPONDER_RETURN_MARGIN_SECONDS
        lock_acquired = events_started = runtime_started = return_started = None
        stage, status, reason = "lock", "unavailable", "host_error"
        judgment = Judgment({}, INTERVIEW_SKILL)

        def record_judgment(result: Judgment) -> None:
            nonlocal judgment
            judgment = result

        try:
            async with asyncio.timeout_at(deadline), self._lock:
                lock_acquired = loop.time()
                stage = "authorization"
                self._activate(principal.session_id)
                game = self._reader.load(self.case, principal.session_id)
                if (
                    game is None
                    or game.verdict is None
                    or public_verdict(game.verdict) != verdict
                    or (request["caseId"], request["caseVersion"])
                    != (self.case.case_id, self.case.case_version)
                    or principal.npc_id not in game.interviewed_npc_ids()
                ):
                    raise ContractError(
                        "FORBIDDEN", "현재 세션의 확정 판정과 면담 주민이 필요합니다."
                    )

                events_started = loop.time()
                stage = "events"
                # The background consumer can lag behind the committed verdict. Apply the
                # remaining approved events first. Finalized games have no autonomy candidates.
                while (
                    self._store.load(principal.session_id)["afterSequence"] < game.latest_sequence
                ):
                    if not self._active(principal.session_id):
                        raise ContractError("SESSION_MISMATCH", "The game session was replaced")
                    await self.runtime.consume(principal.session_id, self._page)
                    await asyncio.sleep(0)

                interview = {
                    "sessionId": principal.session_id,
                    "caseId": request["caseId"],
                    "caseVersion": request["caseVersion"],
                    "npcId": principal.npc_id,
                    "requestId": verdict["verdictId"],
                    "stateVersion": game.state_version,
                    "locationId": game.npc_location(principal.npc_id),
                    "gameMinute": game.game_minute,
                    "action": {
                        "type": "question",
                        "npcId": principal.npc_id,
                        "text": "조사 종료",
                    },
                    "previousTurns": request["previousTurns"],
                    "presentedEvidence": None,
                }
                runtime_started = loop.time()
                stage = "runtime"
                reaction = await self.runtime.respond_ending(
                    principal,
                    verdict,
                    interview,
                    request["approvedStatements"],
                    deadline=deadline,
                    on_judgment=record_judgment,
                )
                return_started = loop.time()
                stage = "return"
                if return_started >= deadline:
                    raise TimeoutError
                status, reason = reaction["status"], judgment.failure
                stage = judgment.stage or stage
                return reaction
        except TimeoutError:
            reason = "timeout"
            # Give an authorized, still-current verdict a safe response before the
            # caller's five-second limit. Unverified requests stay on the server path.
            if events_started is None or not self._active(principal.session_id):
                raise
            if return_started is None:
                return_started = loop.time()
            reaction = fallback_ending(principal, verdict)
            status = reaction["status"]
            return reaction
        except asyncio.CancelledError:
            reason = "cancelled"
            raise
        except ContractError as exc:
            reason = exc.code
            raise
        finally:
            finished = loop.time()
            processing_end = return_started if return_started is not None else finished
            logger.info(
                "npc.ending_response verdict=%s npc=%s status=%s stage=%s reason=%s "
                "skill=%s version=%s selected=%s loaded=%s requests=%s responses=%s "
                "input_tokens=%d output_tokens=%d lock_wait_seconds=%.3f event_seconds=%.3f "
                "runtime_seconds=%.3f selection_seconds=%.3f submission_seconds=%.3f "
                "output_seconds=%.3f return_seconds=%.3f elapsed_seconds=%.3f",
                verdict["verdictId"],
                principal.npc_id,
                status,
                stage,
                reason,
                judgment.skill,
                judgment.skill_version,
                judgment.selected,
                judgment.loaded,
                judgment.requests if judgment.stage is not None else None,
                judgment.responses if judgment.stage is not None else None,
                judgment.input_tokens,
                judgment.output_tokens,
                (lock_acquired if lock_acquired is not None else processing_end) - started,
                (
                    (runtime_started if runtime_started is not None else processing_end)
                    - events_started
                )
                if events_started is not None
                else 0,
                processing_end - runtime_started if runtime_started is not None else 0,
                judgment.selection_seconds,
                judgment.submission_seconds,
                judgment.output_seconds,
                finished - processing_end,
                finished - started,
            )


def presented_scope(game: GameSession, npc_id: str, presented: Record | None) -> Record | None:
    """Project only the fragments B permits this NPC to know on presentation."""
    if presented is None:
        return None
    source = game.case.evidence[presented["id"]]
    fragments = source.get("fragments")
    if not fragments:
        return presented
    allowed = [
        fragments[fragment]
        for fragment, rule in source.get("shareFragments", {}).items()
        if fragment in fragments and (npc_id in rule["knownBy"] or rule["openedByPresentation"])
    ]
    return {**presented, "detail": " ".join(allowed) or "이 NPC에게 공개된 발췌가 없습니다."}


def interview_inputs(context: Record) -> DecisionInputs:
    """Use the scoped server context; score repetition without copying private event data."""
    action = context["action"]
    recent = context["previousTurns"][-3:]
    repeated = sum(
        turn["question"] == action.get("text") for turn in recent if turn["question"] is not None
    )
    return DecisionInputs(context, context["stateVersion"], pressure=20 * repeated)


@contextmanager
def game_execution(
    game_db: Path,
    npc_db: Path,
    grants: dict[str, Grant],
    *,
    model: Model,
    project: GameProjection,
    related: Callable[[Record], Sequence[str]],
    effects: EventEffects,
    fragments: FragmentSource = no_fragments,
    limits: Limits = Limits(),
    structured_interviews: bool = False,
):
    """Compose real servers without coupling the B package to the A runtime."""
    if game_db.resolve() == npc_db.resolve():
        raise ValueError("Use separate game and private NPC databases")
    with ExitStack() as resources:
        reader = SessionStore(game_db)
        resources.callback(reader.close)
        mcp_store = SessionStore(game_db)
        resources.callback(mcp_store.close)
        bridge = GameNpcBridge(
            reader=reader,
            store=RuntimeStore(npc_db),
            model=model,
            project=project,
            related=related,
            effects=effects,
            fragments=fragments,
            grants=grants,
            limits=limits,
        )

        async def respond(context: Record) -> Record | None:
            owner = NpcPrincipal(context["sessionId"], context["npcId"])
            return await bridge.interview(owner, interview_inputs(context))

        app = create_app(
            game_db,
            npc_initializer=bridge.initialize,
            responder=respond if structured_interviews else None,
            # B runs its synchronous reactor in AnyIO's threadpool, outside the game lock.
            ending_reactor=lambda request: from_thread.run(bridge.ending, request),
        )
        resources.callback(app.state.store.close)
        server = create_server(
            mcp_store,
            grants,
            case=bridge.case,
            npc_tool_handler=bridge.npc_tool_handler,
            responder=respond if structured_interviews else None,
            require_npc_tools=True,
        )
        yield app, server, bridge
