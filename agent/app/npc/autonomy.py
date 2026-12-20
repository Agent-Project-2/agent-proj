"""Independent NPC host entry points for initialization, judgment and event consumption."""

import asyncio
import logging
from collections import Counter
from collections.abc import Awaitable, Callable, Sequence
from copy import deepcopy
from dataclasses import dataclass
from functools import partial

from pydantic_ai.models import Model

from ..mcp.game_client import GameClient, Tool
from ..skills.ending import ending_reaction
from ..skills.runtime import REQUEST_LIMIT, GameSkills, Judgment
from .case_01 import CASE_ID, PROFILES
from .contracts import ContractError, Contracts, NpcPrincipal, Record, can_read, meeting_target
from .relationships import VerifiedRelationshipSignal
from .runtime_store import RuntimeStore
from .state import NpcSession, Observation

logger = logging.getLogger(__name__)
INTERVIEW_DEADLINE_SECONDS = 5
INTERVIEW_RETURN_MARGIN_SECONDS = 0.05
_INTERVIEW = {"question", "persuade", "promise", "present_evidence"}
_MAJOR_PLAYER = _INTERVIEW | {"inspect"}


@dataclass(frozen=True)
class Limits:
    session_requests: int = 40
    npcs_per_event: int = 2
    skill_requests: int = REQUEST_LIMIT
    skill_timeout: float = 5
    server_requests: int | None = None

    def __post_init__(self):
        for value in (self.session_requests, self.npcs_per_event, self.skill_requests):
            if type(value) is not int or value < 0:
                raise ValueError("NPC runtime limits must be non-negative integers")
        if self.server_requests is not None and (
            type(self.server_requests) is not int or self.server_requests < 0
        ):
            raise ValueError("Server model request limit must be a non-negative integer")
        if self.skill_requests > REQUEST_LIMIT or not 0 < self.skill_timeout <= 5:
            raise ValueError("Skill settings must fit the two-request, five-second limits")


@dataclass(frozen=True)
class DecisionInputs:
    """Host-authorized scope for one NPC. The runtime builds the private context."""

    interview: Record
    state_version: int
    pressure: int = 0
    disclosure_risk: int = 0
    shares: tuple[Record, ...] = ()
    actions: tuple[Record, ...] = ()
    statement_candidates: tuple[Record, ...] | None = None


type Projection = Callable[[NpcPrincipal, Record, Record | None], DecisionInputs | None]
type EventEffects = Callable[
    [Record], tuple[list[Observation], Sequence[VerifiedRelationshipSignal]]
]
type FetchPage = Callable[[str, Record], Awaitable[Record]]


class NpcRuntime:
    def __init__(
        self,
        *,
        case_version: str,
        store: RuntimeStore,
        contracts: Contracts,
        model: Model,
        client: Callable[[NpcPrincipal], GameClient],
        project: Projection,
        related: Callable[[Record], Sequence[str]],
        effects: EventEffects,
        limits: Limits = Limits(),
        session_active: Callable[[str], bool] | None = None,
    ):
        self._case_version, self._store, self._contracts = case_version, store, contracts
        self._model, self._limits = model, limits
        self._client, self._project, self._related, self._effects = (
            client,
            project,
            related,
            effects,
        )
        self._session_active = session_active
        self._active: str | None = None
        self._generation = 0
        self._lock = asyncio.Lock()

    def initialize(self, request: Record) -> Record:
        try:
            self._contracts.validate("agent", "NpcInitializationRequest", request)
            if (request["caseId"], request["caseVersion"]) != (CASE_ID, self._case_version):
                raise ContractError("STALE_STATE", "NPC initialization requires the current case")
            session_id = request["sessionId"]
            state = NpcSession(session_id, self._case_version, contracts=self._contracts)
            checkpoint = self._store.initialize(
                session_id, {"snapshot": state.snapshot(), "afterSequence": 0}
            )
            self._restore(session_id, checkpoint)
            response = {"status": "initialized", **request}
        except ContractError as exc:
            response = {"status": "rejected", "error": exc.payload}
        self._contracts.validate("agent", "NpcInitializationResponse", response)
        return response

    def activate(self, request: Record, confirmation: Record) -> None:
        self._contracts.validate("agent", "NpcInitializationRequest", request)
        self._contracts.validate("agent", "NpcInitializationResponse", confirmation)
        if confirmation != {"status": "initialized", **request}:
            raise ContractError("SESSION_MISMATCH", "NPC initialization confirmation mismatch")
        session = request["sessionId"]
        checkpoint = self._store.load(session)
        snapshot = checkpoint["snapshot"]
        if (request["caseId"], request["caseVersion"]) != (
            snapshot["caseId"],
            snapshot["caseVersion"],
        ):
            raise ContractError("STALE_STATE", "NPC initialization case mismatch")
        self._restore(session, checkpoint)
        if self._active != session:
            self._active = session
            self._generation += 1

    def _restore(self, session: str, checkpoint: Record) -> NpcSession:
        return NpcSession.restore(
            checkpoint["snapshot"],
            session_id=session,
            case_version=self._case_version,
            contracts=self._contracts,
        )

    def _current(self, session: str, generation: int) -> bool:
        return (self._active, self._generation) == (session, generation) and (
            self._session_active is None or self._session_active(session)
        )

    def _apply_page(self, session: str, checkpoint: Record, page: Record):
        self._contracts.validate("game", "EventCursorPage", page)
        after, scanned, latest = (
            checkpoint["afterSequence"],
            page["scannedThroughSequence"],
            page["latestSequence"],
        )
        sequences = [event["sequence"] for event in page["events"]]
        if after > latest:
            raise ContractError("STALE_STATE", "Saved cursor is ahead of the server")
        if (
            not after <= scanned <= latest
            or sequences != sorted(set(sequences))
            or (sequences and sequences[-1] > scanned)
            or page["lastDeliveredSequence"] != (sequences[-1] if sequences else None)
            or page["hasMore"] != (scanned < latest)
            or (page["hasMore"] and scanned == after)
        ):
            raise ContractError("INVALID_REQUEST", "Inconsistent event cursor page")

        state = self._restore(session, checkpoint)
        seen = {row["event"]["eventId"]: row["event"] for row in checkpoint["snapshot"]["entries"]}
        new_ids = []
        for event in page["events"]:
            self._contracts.validate_host_event(event)
            if event["sessionId"] != session:
                raise ContractError("SESSION_MISMATCH", "Approved event belongs to another session")
            if not any(can_read(event["visibility"], npc) for npc in PROFILES):
                raise ContractError("FORBIDDEN", "Approved event is outside the NPC host audience")
            event_id = event["eventId"]
            if event_id in seen:
                if seen[event_id] != event:
                    raise ContractError(
                        "REQUEST_CONFLICT", "Approved event ID has different content"
                    )
                continue
            if event["sequence"] <= after:
                raise ContractError("STALE_STATE", "New event is behind the saved cursor")
            observations, signals = self._effects(deepcopy(event))
            audience = event["visibility"]
            target = event["payload"].get("action", {}).get("npcId")
            if (
                event["type"] == "player_action_applied"
                and target is not None
                and not can_read(audience, target)
            ) or any(
                not can_read(audience, npc)
                for npc in (
                    *(row["ownerNpcId"] for row in observations),
                    *(signal.from_npc_id for signal in signals),
                )
            ):
                raise ContractError("FORBIDDEN", "NPC effect is outside the event audience")
            before = self._state_refs(state, session)
            state.apply_game_event(event, observations, relationship_signals=signals)
            after_state = self._state_refs(state, session)
            changed = tuple(npc for npc in PROFILES if before[npc] != after_state[npc])
            seen[event_id] = event
            targets = self._targets(event, seen)
            new_ids.append((event_id, changed, targets, state.snapshot() if targets else None))

        # The event is claimed before deciding. A crash can drop a proposal, but cannot replay it.
        self._store.checkpoint(
            session, checkpoint, {"snapshot": state.snapshot(), "afterSequence": scanned}
        )
        return seen, new_ids

    @staticmethod
    def _state_refs(state: NpcSession, session: str) -> Record:
        return {npc: state.change_refs(NpcPrincipal(session, npc)) for npc in PROFILES}

    def _targets(self, event: Record, seen: dict[str, Record]) -> tuple[str, ...]:
        event_type, payload = event["type"], event["payload"]
        recipient = meeting_target(event)
        causal = event["causationEventId"]
        if causal is not None:
            parent = seen.get(causal)
            if parent is None or parent.get("causationEventId") is not None:
                return ()
            player_followup = (
                event_type in {"evidence_acquired", "statement_published"}
                and parent["type"] == "player_action_applied"
            )
            if event_type != "information_shared" and recipient is None and not player_followup:
                return ()
        if recipient is not None and causal is not None:
            targets = [recipient]
        elif event_type == "information_shared":
            targets = [payload["recipientNpcId"]]
        elif event_type == "player_action_applied" and payload["action"]["type"] in _MAJOR_PLAYER:
            action = payload["action"]
            targets = [action["npcId"]] if "npcId" in action else self._related(deepcopy(event))
        elif event_type in {"evidence_acquired", "statement_published"}:
            targets = self._related(deepcopy(event))
        else:
            return ()
        return tuple(
            npc
            for npc in dict.fromkeys(targets)
            if npc in PROFILES and can_read(event["visibility"], npc)
        )[: self._limits.npcs_per_event]

    async def consume(self, session: str, fetch: FetchPage, *, limit: int = 50) -> list[Record]:
        generation = self._generation
        current = partial(self._current, session, generation)
        async with self._lock:
            if not current():
                raise ContractError("SESSION_MISMATCH", "An active NPC session is required")
            checkpoint = self._store.load(session)
            request = {"afterSequence": checkpoint["afterSequence"], "limit": limit}
            self._contracts.validate("game", "EventCursorRequest", request)
            page = deepcopy(await fetch(session, request))
            if not current():
                return []
            seen, new_ids = self._apply_page(session, checkpoint, page)
            results = []
            for event_id, changed, targets, snapshot in new_ids:
                event = seen[event_id]
                logger.info(
                    "npc.approved session=%s event=%s cause=%s request=%s type=%s changed_npcs=%s",
                    session,
                    event_id,
                    event["causationEventId"],
                    event["requestId"],
                    event["type"],
                    changed,
                )
                for npc in targets:
                    if not current():
                        return []
                    try:
                        result = await self._decide(
                            NpcPrincipal(session, npc), event, snapshot, current
                        )
                    except ContractError as exc:
                        result = {"status": "withheld", "reason": exc.code}
                        logger.info(
                            "npc.withheld session=%s event=%s npc=%s code=%s",
                            session,
                            event_id,
                            npc,
                            exc.code,
                        )
                    if not current():
                        return []
                    results.append({"eventId": event_id, "npcId": npc, **result})
            return results

    def _skills(
        self, session: str, current: Callable[[], bool], *, deadline: float | None = None
    ) -> GameSkills:
        def reserve_request() -> str | None:
            if not current():
                return "session_budget"
            return self._store.reserve_model_request(
                session, self._limits.session_requests, self._limits.server_requests
            )

        return GameSkills(
            self._model,
            contracts=self._contracts,
            request_limit=self._limits.skill_requests,
            timeout_seconds=self._limits.skill_timeout,
            reserve_request=reserve_request,
            deadline=deadline,
        )

    async def respond_interview(
        self,
        principal: NpcPrincipal,
        inputs: DecisionInputs,
        *,
        focus_refs: tuple[Record, ...] | None = None,
        deadline: float | None = None,
        public_statements: Sequence[Record] = (),
        shared_evidence: Sequence[Record] = (),
    ) -> Judgment | None:
        """Prepare a pre-approval interview response for the trusted game host."""
        session = principal.session_id
        current = partial(self._current, session, self._generation)
        loop = asyncio.get_running_loop()
        if deadline is None:
            deadline = loop.time() + INTERVIEW_DEADLINE_SECONDS
        try:
            async with asyncio.timeout_at(deadline), self._lock:
                if not current():
                    return None
                inputs = deepcopy(inputs)
                state = self._restore(session, self._store.load(session))
                context = state.context(
                    principal,
                    inputs.interview,
                    statement_candidates=inputs.statement_candidates,
                    pressure=inputs.pressure,
                    disclosure_risk=inputs.disclosure_risk,
                )
                skill_deadline = deadline - INTERVIEW_RETURN_MARGIN_SECONDS
                if skill_deadline <= loop.time():
                    raise TimeoutError
                judgment = await self._skills(session, current, deadline=skill_deadline).interview(
                    principal,
                    context,
                    focus_refs=focus_refs,
                    public_statements=public_statements,
                    shared_evidence=shared_evidence,
                )
                if not current():
                    return None
                self._log_judgment(
                    principal,
                    {"eventId": None, "requestId": inputs.interview["requestId"]},
                    context,
                    inputs,
                    judgment,
                )
                return judgment
        except TimeoutError:
            logger.info(
                "npc.interview_unavailable session=%s npc=%s reason=deadline",
                session,
                principal.npc_id,
            )
            return None

    async def respond_ending(
        self,
        principal: NpcPrincipal,
        verdict: Record,
        interview: Record,
        approved: Sequence[Record],
        *,
        deadline: float | None = None,
        on_judgment: Callable[[Judgment], None] | None = None,
    ) -> Record:
        """Use the current NPC checkpoint and the same persisted model budget as interviews."""
        session = principal.session_id
        current = partial(self._current, session, self._generation)
        async with self._lock:
            if not current():
                raise ContractError("SESSION_MISMATCH", "The game session was replaced")
            state = self._restore(session, self._store.load(session))
            context = state.context(principal, interview)
            counts = Counter(turn["intent"] for turn in interview["previousTurns"])
            ending = {
                "sessionId": session,
                "caseVersion": interview["caseVersion"],
                "verdictId": verdict["verdictId"],
                "npcId": principal.npc_id,
                "ending": verdict["ending"],
                "visibleStatements": [
                    row for row in approved if can_read(row["visibility"], principal.npc_id)
                ],
                # Summarize player actions with counts rather than treating raw player
                # questions or assertions as factual inputs to the final reaction.
                "memoryRefs": [
                    row["memoryId"]
                    for row in context["memories"]
                    if not (
                        row["kind"] == "conversation"
                        and row["sourceActorId"] == "investigator"
                        and row["originSourceRef"]["type"] == "event"
                    )
                ],
                "relationships": context["relationships"],
                "investigationSummary": (
                    f"질문 {counts['question']}회, 설득 {counts['persuade']}회, "
                    f"약속 {counts['promise']}회, 증거 제시 {counts['present_evidence']}회."
                ),
            }
            skill_deadline = (
                None if deadline is None else deadline - INTERVIEW_RETURN_MARGIN_SECONDS
            )
            reaction = await ending_reaction(
                self._skills(session, current, deadline=skill_deadline),
                state,
                principal,
                ending,
                verdict=verdict,
                interview=interview,
                approved_statements=approved,
                on_judgment=on_judgment,
            )
            if not current():
                raise ContractError("SESSION_MISMATCH", "The game session was replaced")
            return reaction

    async def poll(self, principal: NpcPrincipal) -> Record | None:
        """Resume a pending write after reconnect, with one fresh decision on confirmed stale."""
        session, npc = principal.session_id, principal.npc_id
        current = partial(self._current, session, self._generation)
        async with self._lock:
            if not current():
                return None
            client = self._bound_client(principal)
            result = await client.poll(current=current)
            if not current():
                return None
            if (
                not result
                or result["status"] != "found"
                or not result.get("replanEligible")
                or result["receipt"].get("error", {}).get("code") != "STALE_STATE"
            ):
                return result
            snapshot = self._store.load(session)["snapshot"]
            event = next(
                (
                    row["event"]
                    for row in snapshot["entries"]
                    if row["event"]["eventId"] == result["causationEventId"]
                ),
                None,
            )
            if event is None or not can_read(event["visibility"], npc):
                return result
            latest = await client.read(Tool.WORLD)
            if not current() or latest["kind"] != "ok":
                return result if current() else None
            fresh = await self._decide(principal, event, snapshot, current, world=latest["value"])
            return fresh if current() else None

    def _bound_client(self, principal: NpcPrincipal) -> GameClient:
        client = self._client(principal)
        if client.binding != (principal.session_id, principal.npc_id, True):
            raise ContractError("FORBIDDEN", "MCP binding does not match the judging NPC")
        return client

    async def _decide(
        self,
        principal: NpcPrincipal,
        event: Record,
        snapshot: Record,
        current: Callable[[], bool],
        *,
        world: Record | None = None,
    ) -> Record:
        session = principal.session_id
        client = None
        for attempt in range(1 if world is not None else 2):
            inputs = deepcopy(self._project(principal, deepcopy(event), deepcopy(world)))
            if inputs is None or not current():
                return {"status": "withheld", "reason": "unavailable"}
            state = self._restore(
                session, {"snapshot": snapshot} if world is None else self._store.load(session)
            )
            state.require_owner(principal, inputs.interview["sessionId"], inputs.interview["npcId"])
            context = state.context(
                principal,
                inputs.interview,
                share_candidates=inputs.shares,
                statement_candidates=inputs.statement_candidates,
                pressure=inputs.pressure,
                disclosure_risk=inputs.disclosure_risk,
            )
            skills = self._skills(session, current)
            judgment = await skills.autonomy(
                principal, context, event, action_candidates=inputs.actions
            )
            if not current():
                return {"status": "withheld", "reason": "session_changed"}
            self._log_judgment(principal, event, context, inputs, judgment)
            decision = judgment.value["decision"]

            # Skills can attach a verified expression to a host-granted action.
            def execution_args(action):
                return {key: value for key, value in action.items() if key != "utterance"}

            if judgment.action is not None and any(
                execution_args(judgment.action) == execution_args(grant) for grant in inputs.actions
            ):
                tool, candidate = Tool.NPC_ACTION, {"action": judgment.action}
            elif (
                decision["decision"] == "share"
                and decision["candidate"] in context["shareCandidates"]
            ):
                tool, candidate = Tool.SHARE, {"candidate": decision["candidate"]}
            else:
                return {"status": "withheld", "reason": judgment.failure or decision.get("reason")}

            client = client or self._bound_client(principal)
            version = inputs.state_version if world is None else world["stateVersion"]
            result = await client.write(
                tool,
                current=current,
                replan=world is None,
                causationEventId=event["eventId"],
                expectedStateVersion=version,
                **candidate,
            )
            receipt = result.get("receipt", result)
            if (
                attempt
                or world is not None
                or not current()
                or receipt.get("error", {}).get("code") != "STALE_STATE"
            ):
                return result
            latest = await client.read(Tool.WORLD)
            if latest["kind"] != "ok" or not current():
                return {"status": "withheld", "reason": "stale_refresh_failed"}
            world = latest["value"]
        raise AssertionError("Unreachable stale retry")

    @staticmethod
    def _log_judgment(
        principal: NpcPrincipal,
        event: Record,
        context: Record,
        inputs: DecisionInputs,
        judgment: Judgment,
    ) -> None:
        logger.info(
            "npc.judgment session=%s event=%s interview_request=%s npc=%s skill=%s version=%s selected=%s loaded=%s "
            "memories=%s relationships=%s actions=%s shares=%s judgment=%s source=%s fallback=%s "
            "requests=%s input_tokens=%s output_tokens=%s elapsed_seconds=%.3f "
            "model_seconds=%.3f output_seconds=%.3f question_trace=%s",
            principal.session_id,
            event["eventId"],
            event["requestId"],
            principal.npc_id,
            judgment.skill,
            judgment.skill_version,
            judgment.selected,
            judgment.loaded,
            len(context["memories"])
            if judgment.question_trace is not None
            else tuple(row["memoryId"] for row in context["memories"]),
            tuple(row["toActorId"] for row in context["relationships"]),
            tuple(row["type"] for row in inputs.actions),
            tuple(
                (row["recipientNpcId"], row["sourceRef"]["id"])
                for row in context["shareCandidates"]
            ),
            judgment.judgment,
            judgment.result_source,
            judgment.failure,
            judgment.requests,
            judgment.input_tokens,
            judgment.output_tokens,
            judgment.latency_seconds,
            judgment.model_seconds,
            judgment.output_seconds,
            judgment.question_trace,
        )
