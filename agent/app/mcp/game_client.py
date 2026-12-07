"""Authenticated host-side game tools over the official MCP SDK."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from copy import deepcopy
from enum import StrEnum
from time import time
from uuid import uuid4

from mcp import MCPError, types

from ..npc.contracts import CONTRACT_VERSION, ContractError, Contracts, Record, can_read
from ..npc.runtime_store import RuntimeStore
from .connection import Connection

logger = logging.getLogger(__name__)
RETRY_DELAYS = (1, 3)
RESPONSE_TIMEOUT = 5
LOOKUP_INTERVAL = 3
_UNAVAILABLE = {"code": "RESPONSE_UNAVAILABLE", "message": "현재 요청의 응답을 확인할 수 없습니다."}


class Tool(StrEnum):
    WORLD = "get_world_state"
    EVIDENCE = "get_accessible_evidence"
    RECORDS = "get_investigation_records"
    ADD_RECORD = "add_investigation_record"
    PRESENT = "present_evidence"
    MEMORY = "get_npc_memory"
    RELATIONSHIP = "get_relationship"
    SHARE = "send_message"
    NPC_ACTION = "request_npc_action"
    RESULT = "get_action_result"


_READ = {Tool.WORLD, Tool.EVIDENCE, Tool.RECORDS, Tool.MEMORY, Tool.RELATIONSHIP}
_NPC_ONLY = {Tool.MEMORY, Tool.RELATIONSHIP, Tool.SHARE, Tool.NPC_ACTION}
_INVESTIGATOR_ONLY = {Tool.RECORDS, Tool.ADD_RECORD, Tool.PRESENT}
type Transport = Callable[[str, Record], Awaitable[types.CallToolResult | None]]


def sdk_transport(
    connection: Callable[[], Connection | None], *, credential_metadata: Record | None = None
) -> Transport:
    """Bind credentials from the host's authenticated connection, outside tool arguments."""
    metadata = deepcopy(credential_metadata)

    async def call(name: str, arguments: Record) -> types.CallToolResult | None:
        current = connection()
        if current is None:
            return None
        return await current.session.call_tool(name, arguments, meta=deepcopy(metadata))

    return call


class GameClient:
    """One authenticated B-issued actor/session binding. Writes are host-authorized."""

    def __init__(
        self,
        *,
        session_id: str,
        actor_id: str,
        npc: bool,
        transport: Transport,
        authorize: Callable[[Tool, Record], bool],
        contracts: Contracts,
        store: RuntimeStore,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time,
    ):
        contracts.validate("core", "Id", session_id)
        contracts.validate("core", "Id", actor_id)
        self._session_id, self._actor_id, self._npc = session_id, actor_id, npc
        self._transport, self._authorize = transport, authorize
        self._contracts, self._store = contracts, store
        self._sleep, self._clock = sleep, clock
        self._lock = asyncio.Lock()

    @property
    def binding(self) -> tuple[str, str, bool]:
        return self._session_id, self._actor_id, self._npc

    def _arguments(self, tool: Tool, fields: Record) -> Record:
        args = {"sessionId": self._session_id, **deepcopy(fields)}
        self._contracts.validate("mcp", "Call", {"name": tool.value, "arguments": args})
        if args["sessionId"] != self._session_id:
            raise ContractError("SESSION_MISMATCH", "Tool call belongs to another session")
        if "expectedStateVersion" in args and type(args["expectedStateVersion"]) is not int:
            raise ContractError("INVALID_REQUEST", "State version must be an integer")
        if (
            (tool in _NPC_ONLY and not self._npc)
            or (tool in _INVESTIGATOR_ONLY and self._npc)
            or (tool == Tool.MEMORY and args["npcId"] != self._actor_id)
            or not self._authorize(tool, deepcopy(args))
        ):
            raise ContractError("FORBIDDEN", "Tool call is outside the authenticated scope")
        return args

    async def _exchange(self, tool: Tool, args: Record) -> Record | None:
        async with asyncio.timeout(RESPONSE_TIMEOUT):
            response = await self._transport(tool.value, deepcopy(args))
        if response is None:
            return None  # The authenticated SDK connection was unavailable before sending.
        if not isinstance(response, types.CallToolResult):
            raise ContractError("INVALID_REQUEST", "Unexpected MCP response type")
        result = response.structured_content
        if (
            not isinstance(result, dict)
            or type(result.get("contractVersion")) is not int
            or result["contractVersion"] != CONTRACT_VERSION
        ):
            logger.warning(
                "mcp.invalid_contract_version session=%s actor=%s tool=%s",
                self._session_id,
                self._actor_id,
                tool,
            )
            raise ContractError("INVALID_REQUEST", "Invalid versioned tool response")
        if result.get("name") != tool.value:
            raise ContractError("INVALID_REQUEST", "Tool name does not match the request")
        self._contracts.validate("mcp", "VersionedResult", result)
        outcome = result["outcome"]
        denied = outcome["kind"] == "error" or outcome.get("value", {}).get("status") in {
            "rejected",
            "failed",
        }
        if response.is_error != denied:
            raise ContractError("INVALID_REQUEST", "Tool error flag disagrees with outcome")
        value = outcome.get("value")
        if (
            tool == Tool.MEMORY
            and value
            and any(
                row["ownerNpcId"] != self._actor_id
                or not can_read(row["visibility"], self._actor_id)
                for row in value["memories"]
            )
        ):
            raise ContractError("FORBIDDEN", "Tool returned memory outside the authenticated scope")
        if tool == Tool.RELATIONSHIP and value and value["relationship"] is not None:
            row = value["relationship"]
            if (row["fromNpcId"], row["toActorId"]) != (self._actor_id, args["targetActorId"]):
                raise ContractError("FORBIDDEN", "Tool returned an unrelated relationship")
        return deepcopy(outcome)

    async def read(self, tool: Tool, **fields) -> Record:
        if not isinstance(tool, Tool) or tool not in _READ:
            raise ContractError("FORBIDDEN", "A supported read tool is required")
        args = self._arguments(tool, fields)
        try:
            return await self._exchange(tool, args) or {
                "kind": "error",
                "error": _UNAVAILABLE.copy(),
            }
        except (MCPError, TimeoutError, OSError, RuntimeError, ContractError):
            return {"kind": "error", "error": _UNAVAILABLE.copy()}

    async def write(
        self,
        tool: Tool,
        *,
        current: Callable[[], bool] = lambda: True,
        replan: bool = False,
        **fields,
    ) -> Record:
        if not isinstance(tool, Tool) or tool in _READ or tool == Tool.RESULT:
            raise ContractError("FORBIDDEN", "A supported write tool is required")
        if {"sessionId", "requestId"} & fields.keys():
            raise ContractError("INVALID_REQUEST", "The host assigns session and request IDs")
        request_id = uuid4().hex
        args = self._arguments(tool, {"requestId": request_id, **fields})
        scope = (self._session_id, self._actor_id)
        async with self._lock:
            pending = self._store.pending(*scope)
            if pending:
                return {"status": "pending", "requestId": pending[0]}
            # A versioned read is the preflight for the current authenticated transport.
            world = await self.read(Tool.WORLD)
            if not current() or world["kind"] != "ok":
                return {"status": "withheld", "reason": "connection_or_session"}
            if not self._store.reserve_write(
                *scope,
                request_id,
                self._clock() + RESPONSE_TIMEOUT * 3 + sum(RETRY_DELAYS),
                fields.get("causationEventId"),
                replan,
            ):
                pending = self._store.pending(*scope)
                return (
                    {"status": "pending", "requestId": pending[0]}
                    if pending
                    else {"status": "withheld", "reason": "concurrent_write"}
                )

            for delay in (0, *RETRY_DELAYS):
                if delay:
                    await self._sleep(delay)
                if not current():
                    # No send occurred, or the previous attempt explicitly returned not_sent.
                    self._store.settle_write(*scope, request_id)
                    return {"status": "withheld", "reason": "session_changed"}
                try:
                    outcome = await self._exchange(tool, args)
                    if outcome is None:
                        receipt = self._failure(request_id, "not_sent")
                    elif outcome["kind"] == "error":
                        code = outcome["error"]["code"]
                        receipt = (
                            self._failure(request_id, "unknown")
                            if code == "RESPONSE_UNAVAILABLE"
                            else {
                                "status": "rejected",
                                "requestId": request_id,
                                "error": outcome["error"],
                            }
                        )
                    else:
                        receipt = outcome["value"]
                        if receipt.get("requestId") != request_id:
                            raise ContractError("INVALID_REQUEST", "Receipt request ID mismatch")
                except (MCPError, TimeoutError, OSError, RuntimeError, ContractError):
                    receipt = self._failure(request_id, "unknown")
                self._log(tool, receipt, fields.get("causationEventId"))
                if receipt.get("application") != "not_sent":
                    break

            if receipt.get("application") == "unknown":
                if current():
                    return await self._lookup(request_id, current, first=True)
                return {"status": "unconfirmed", "requestId": request_id}
            self._store.settle_write(*scope, request_id)
            return receipt if current() else {"status": "withheld", "reason": "session_changed"}

    async def poll(self, *, current: Callable[[], bool] = lambda: True) -> Record | None:
        async with self._lock:
            pending = self._store.pending(self._session_id, self._actor_id)
            if pending is None or not current():
                return None
            request_id, cause, replan = pending
            result = await self._lookup(request_id, current)
            if cause is not None:
                result["causationEventId"] = cause
                result["replanEligible"] = replan
            return result

    async def _lookup(self, request_id: str, current: Callable[[], bool], *, first=False) -> Record:
        scope = (self._session_id, self._actor_id)
        if first:
            # The sender finished; allow the first lookup immediately.
            self._store.release_lookup(*scope, request_id, self._clock())
        if not self._store.reserve_lookup(*scope, request_id, self._clock(), LOOKUP_INTERVAL):
            return {"status": "pending", "requestId": request_id}
        result = {"status": "unconfirmed", "requestId": request_id}
        try:
            outcome = await self._exchange(
                Tool.RESULT, self._arguments(Tool.RESULT, {"requestId": request_id})
            )
            if current() and outcome and outcome["kind"] == "ok":
                value = outcome["value"]
                if value["status"] == "found":
                    receipt = value["receipt"]
                    if receipt.get("requestId") == request_id and receipt["status"] != "failed":
                        result = {**value, "requestId": request_id}
                else:
                    result = {**value, "requestId": request_id}
        except (MCPError, TimeoutError, OSError, RuntimeError, ContractError):
            pass
        if result["status"] in {"found", "not_applied"}:
            self._store.settle_write(*scope, request_id)
        self._log(Tool.RESULT, result)
        return result

    @staticmethod
    def _failure(request_id: str, application: str) -> Record:
        return {
            "status": "failed",
            "requestId": request_id,
            "error": _UNAVAILABLE.copy(),
            "application": application,
        }

    def _log(self, tool: Tool, result: Record, cause=None) -> None:
        receipt = result.get("receipt", result)
        logger.info(
            "mcp tool=%s session=%s actor=%s cause=%s request=%s status=%s code=%s event=%s application=%s",
            tool,
            self._session_id,
            self._actor_id,
            cause,
            result.get("requestId"),
            result["status"],
            receipt.get("error", {}).get("code"),
            receipt.get("eventId"),
            receipt.get("application"),
        )
