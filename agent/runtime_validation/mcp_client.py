import asyncio
import json
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from secrets import token_urlsafe
from typing import Literal, TextIO

from mcp import ClientSession, MCPError, StdioServerParameters, stdio_client, types

from .mcp_server import GRANT_META_KEY, GRANTS_ENV, Scope
from .scenario import SCENARIOS

TRANSPORT_ERRORS = {types.CONNECTION_CLOSED, types.REQUEST_TIMEOUT}
SHARE_TOOL = "request_information_share"


@dataclass(frozen=True)
class Connection:
    session: ClientSession
    initialized: types.InitializeResult


def fixture_parameters() -> tuple[StdioServerParameters, dict[Scope, str]]:
    grants = {
        (game_session, npc): token_urlsafe(32)
        for game_session, scenario in SCENARIOS.items()
        for npc in (scenario.speaker_id, scenario.recipient_id)
    }
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agent.runtime_validation.mcp_server"],
        cwd=Path(__file__).resolve().parents[2],
        env={GRANTS_ENV: json.dumps({token: scope for scope, token in grants.items()})},
    )
    return parameters, grants


@asynccontextmanager
async def connect_stdio(parameters: StdioServerParameters, *, errlog: TextIO | None = None):
    async with AsyncExitStack() as stack:
        try:
            read, write = await stack.enter_async_context(
                stdio_client(parameters, errlog=errlog if errlog is not None else sys.stderr)
            )
            session = await stack.enter_async_context(
                ClientSession(read, write, read_timeout_seconds=5.0)
            )
            initialized = await session.initialize()
        except OSError:
            connection = None
        except MCPError as exc:
            if exc.code not in TRANSPORT_ERRORS:
                raise
            connection = None
        else:
            connection = Connection(session, initialized)
        yield connection


async def call_tool(
    connection: Connection, name: str, args: dict[str, object], grant: str | None
) -> dict[str, object]:
    meta = {GRANT_META_KEY: grant} if grant is not None else None
    try:
        result = await connection.session.call_tool(name, args, meta=meta)
    except MCPError as exc:
        if exc.code in TRANSPORT_ERRORS:
            raise
        return {"kind": "rpc_error", "rpc_code": exc.code, "code": exc.message}
    if not isinstance(result, types.CallToolResult) or not isinstance(
        result.structured_content, dict
    ):
        raise RuntimeError("Unexpected MCP fixture response")
    return {"kind": "tool_error" if result.is_error else "ok", **result.structured_content}


def unavailable_share(application: Literal["not_sent", "unknown"]) -> dict[str, object]:
    return {
        "kind": "fallback",
        "status": "withheld",
        "code": "mcp_unavailable",
        "application": application,
    }


async def request_share(
    connection: Connection | None, args: dict[str, object], grant: str | None
) -> dict[str, object]:
    if connection is None:
        return unavailable_share("not_sent")
    try:
        return await call_tool(connection, SHARE_TOOL, args, grant)
    except MCPError as exc:
        if exc.code not in TRANSPORT_ERRORS:
            raise
        # An acknowledgement lost after a write cannot prove that the write did not happen.
        return unavailable_share("unknown")


async def inspect_sessions(
    connection: Connection,
    grants: dict[Scope, str],
    share: dict[str, object],
    trace: list[dict[str, object]],
) -> dict[str, object]:
    init = connection.initialized
    trace.append(
        {
            "method": "initialize",
            "protocol_version": init.protocol_version,
            "server": init.server_info.name,
            "server_version": init.server_info.version,
        }
    )
    tools = await connection.session.list_tools()
    trace.append({"method": "tools/list", "tools": [tool.name for tool in tools.tools]})

    async def step(
        label: str, tool: str, args: dict[str, object], grant: str | None
    ) -> dict[str, object]:
        result = await call_tool(connection, tool, args, grant)
        trace.append(
            {
                "step": label,
                "method": "tools/call",
                "tool": tool,
                "arguments": args,
                "result": result,
            }
        )
        return result

    trust = SCENARIOS["trust"]
    sender_grant = grants[("trust", trust.speaker_id)]
    receiver_grant = grants[("trust", trust.recipient_id)]
    receiver = {"game_session_id": "trust", "npc_id": trust.recipient_id}
    sender = {"game_session_id": "trust", "npc_id": trust.speaker_id}
    case = {"game_session_id": "trust"}
    before_fact = await step("case_before", "get_case_record", case, sender_grant)
    await step("sender_memory", "get_npc_memory", sender, sender_grant)
    await step("trust_relationship", "get_npc_relationship", receiver, sender_grant)
    before = await step("receiver_before", "get_npc_memory", receiver, receiver_grant)
    await step("approved_share", SHARE_TOOL, share, sender_grant)
    await step("receiver_after_share", "get_npc_memory", receiver, receiver_grant)
    await step("duplicate_share", SHARE_TOOL, share, sender_grant)
    await step(
        "conflicting_replay", SHARE_TOOL, {**share, "clue_id": "test_private_note"}, sender_grant
    )
    await step("foreign_memory", "get_npc_memory", sender, receiver_grant)
    await step(
        "foreign_session",
        "get_npc_memory",
        {**receiver, "game_session_id": "pressure"},
        receiver_grant,
    )
    await step("missing_grant", "get_npc_memory", sender, None)
    await step("invalid_grant", "get_npc_memory", sender, "invalid-fixture-grant")
    await step("unauthorized_share", SHARE_TOOL, share, receiver_grant)
    await step("missing_npc", SHARE_TOOL, {**share, "recipient_id": "missing_npc"}, sender_grant)
    await step(
        "missing_memory_npc",
        "get_npc_memory",
        {**receiver, "npc_id": "missing_npc"},
        receiver_grant,
    )
    await step("invalid_argument", SHARE_TOOL, {**share, "request_id": 1}, sender_grant)
    await step("spoofed_actor", SHARE_TOOL, {**share, "actor_id": trust.speaker_id}, receiver_grant)
    await step(
        "private_clue",
        SHARE_TOOL,
        {**share, "request_id": "private_1", "clue_id": "test_private_note"},
        sender_grant,
    )
    await step(
        "illegal_fact_argument", SHARE_TOOL, {**share, "recorded_time": "00:00"}, sender_grant
    )
    await step(
        "write_case_fact", "update_case_fact", {**case, "recorded_time": "00:00"}, sender_grant
    )
    after = await step("receiver_after_rejections", "get_npc_memory", receiver, receiver_grant)
    after_fact = await step("case_after", "get_case_record", case, sender_grant)

    pressure = SCENARIOS["pressure"]
    pressure_grant = grants[("pressure", pressure.speaker_id)]
    pressure_receiver_grant = grants[("pressure", pressure.recipient_id)]
    pressure_receiver = {"game_session_id": "pressure", "npc_id": pressure.recipient_id}
    await step("pressure_relationship", "get_npc_relationship", pressure_receiver, pressure_grant)
    pressure_before = await step(
        "pressure_before", "get_npc_memory", pressure_receiver, pressure_receiver_grant
    )
    await step(
        "pressure_share", SHARE_TOOL, {**share, "game_session_id": "pressure"}, pressure_grant
    )
    pressure_after = await step(
        "pressure_after", "get_npc_memory", pressure_receiver, pressure_receiver_grant
    )

    return {
        "trust_receiver_before": before,
        "trust_receiver_after": after,
        "pressure_receiver_before": pressure_before,
        "pressure_receiver_after": pressure_after,
        "case_before": before_fact,
        "case_after": after_fact,
    }


async def run_demo() -> dict[str, object]:
    parameters, grants = fixture_parameters()
    trace: list[dict[str, object]] = []
    trust = SCENARIOS["trust"]
    sender_grant = grants[("trust", trust.speaker_id)]
    share = {
        "game_session_id": "trust",
        "request_id": "request_1",
        "recipient_id": trust.recipient_id,
        "clue_id": trust.clue_id,
    }
    report = {"transport": "stdio", "sdk_version": version("mcp"), "trace": trace}
    async with connect_stdio(parameters) as connection:
        if connection is None:
            return {**report, "result": unavailable_share("not_sent")}
        try:
            state = await inspect_sessions(connection, grants, share, trace)
        except MCPError as exc:
            if exc.code not in TRANSPORT_ERRORS:
                raise
            return {**report, "result": unavailable_share("unknown")}

    after_close = await request_share(connection, share, sender_grant)
    trace.append(
        {
            "step": "after_server_shutdown",
            "operation": "request_share",
            "result": after_close,
        }
    )

    missing_executable = StdioServerParameters(command=f"{sys.executable}.missing-mcp-validation")
    async with connect_stdio(missing_executable) as unavailable:
        failed_start = await request_share(unavailable, share, sender_grant)
    trace.append({"step": "failed_server_start", "operation": "connect", "result": failed_start})

    return {**report, "state": state}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run_demo()), ensure_ascii=False, indent=2))
