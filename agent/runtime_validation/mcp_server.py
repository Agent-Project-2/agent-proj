import asyncio
import os
from dataclasses import asdict, dataclass, field
from typing import Annotated

from mcp import MCPError, stdio_server, types
from mcp.server import Server, ServerRequestContext
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from .scenario import SCENARIOS, Scenario

GRANTS_ENV = "RUNTIME_VALIDATION_MCP_GRANTS"
GRANT_META_KEY = "agent-proj/runtime-validation-grant"
SERVER_NAME = "agent-runtime-validation"
Scope = tuple[str, str]
Identifier = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")]


class SessionArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    game_session_id: Identifier


class NpcArgs(SessionArgs):
    npc_id: Identifier


class ShareArgs(SessionArgs):
    request_id: Identifier
    recipient_id: Identifier
    clue_id: Identifier


TOOLS = {
    "get_npc_memory": (NpcArgs, "Read the authenticated NPC's own fixture memories."),
    "get_npc_relationship": (NpcArgs, "Read the authenticated NPC's relationship to another NPC."),
    "request_information_share": (ShareArgs, "Request delivery of the fixture clue to an NPC."),
    "get_case_record": (SessionArgs, "Read the fixture's fixed public case record."),
}


@dataclass(frozen=True)
class CaseRecord:
    fact_id: str
    recorded_time: str


CASE_RECORD = CaseRecord("test_case_closed_gate", "21:10")


@dataclass(frozen=True)
class Memory:
    memory_id: str
    clue_id: str
    source_npc_id: str
    origin_event_id: str
    received_event_id: str | None = None


@dataclass(frozen=True)
class Transfer:
    event_id: str
    sender_id: str
    recipient_id: str
    source: Memory


class ToolRejectionError(Exception):
    pass


@dataclass
class GameSession:
    scenario: Scenario
    transfers: dict[tuple[str, str], Transfer] = field(default_factory=dict)

    def require_npc(self, npc_id: str) -> None:
        if npc_id not in (self.scenario.speaker_id, self.scenario.recipient_id):
            raise ToolRejectionError("npc_not_found")

    def initial_memories(self, actor: str) -> list[Memory]:
        if actor == self.scenario.speaker_id:
            return [
                Memory("memory_log", self.scenario.clue_id, actor, "observed_log"),
                Memory("memory_private", "test_private_note", actor, "observed_private_note"),
            ]
        return [Memory("memory_gate", "test_gate_seen", actor, "observed_gate")]

    def memory(self, actor: str, npc: str) -> dict[str, object]:
        self.require_npc(npc)
        if actor != npc:
            raise ToolRejectionError("memory_forbidden")
        records = self.initial_memories(actor)
        records.extend(
            Memory(
                f"memory_{event.event_id}",
                event.source.clue_id,
                event.sender_id,
                event.source.origin_event_id,
                event.event_id,
            )
            for event in self.transfers.values()
            if event.recipient_id == actor
        )
        return {"npc_id": actor, "memories": [asdict(memory) for memory in records]}

    def relationship(self, actor: str, target: str) -> dict[str, object]:
        self.require_npc(target)
        if actor == target:
            raise ToolRejectionError("invalid_relationship")
        trust, pressure = (
            (self.scenario.trust, self.scenario.pressure)
            if actor == self.scenario.speaker_id
            else (60, 0)
        )
        return {"npc_id": actor, "target_id": target, "trust": trust, "pressure": pressure}

    def share(self, actor: str, args: ShareArgs) -> dict[str, object]:
        self.require_npc(args.recipient_id)
        request_key = (actor, args.request_id)
        if (existing := self.transfers.get(request_key)) is not None:
            if (existing.recipient_id, existing.source.clue_id) != (
                args.recipient_id,
                args.clue_id,
            ):
                raise ToolRejectionError("request_conflict")
            return {"status": "replayed", "event_id": existing.event_id}

        if actor != self.scenario.speaker_id or args.recipient_id != self.scenario.recipient_id:
            raise ToolRejectionError("share_forbidden")
        if args.clue_id != self.scenario.clue_id:
            raise ToolRejectionError("clue_forbidden")
        if self.scenario.trust < 70 or self.scenario.pressure > 35:
            raise ToolRejectionError("disclosure_withheld")

        source = self.initial_memories(actor)[0]
        event_id = f"{args.game_session_id}_share_{len(self.transfers) + 1}"
        # The event is the sole mutation. Receiver memory is a projection of that event.
        self.transfers[request_key] = Transfer(event_id, actor, args.recipient_id, source)
        return {"status": "applied", "event_id": event_id}


def create_server(grants: dict[str, Scope]) -> Server:
    games = {key: GameSession(scenario) for key, scenario in SCENARIOS.items()}

    async def list_tools(
        ctx: ServerRequestContext, params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        return types.ListToolsResult(
            tools=[
                types.Tool(
                    name=name, description=description, inputSchema=model.model_json_schema()
                )
                for name, (model, description) in TOOLS.items()
            ]
        )

    async def call_tool(
        ctx: ServerRequestContext, params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        if params.name not in TOOLS:
            raise MCPError(types.INVALID_PARAMS, "unknown_tool")

        try:
            token = (params.meta or {}).get(GRANT_META_KEY)
            scope = grants.get(token) if isinstance(token, str) else None
            if scope is None:
                raise ToolRejectionError("unauthorized")
            game_session_id, actor = scope

            model, _ = TOOLS[params.name]
            args = model.model_validate(params.arguments or {})
            if args.game_session_id != game_session_id:
                raise ToolRejectionError("session_forbidden")
            game = games[game_session_id]

            if isinstance(args, ShareArgs):
                data = game.share(actor, args)
            elif isinstance(args, NpcArgs):
                data = (
                    game.memory(actor, args.npc_id)
                    if params.name == "get_npc_memory"
                    else game.relationship(actor, args.npc_id)
                )
            else:
                data = asdict(CASE_RECORD)
        except ValidationError:
            return tool_result({"code": "invalid_arguments"}, is_error=True)
        except ToolRejectionError as exc:
            return tool_result({"code": str(exc)}, is_error=True)
        return tool_result(data)

    return Server(SERVER_NAME, version="0.1.0", on_list_tools=list_tools, on_call_tool=call_tool)


def tool_result(data: dict[str, object], *, is_error: bool = False) -> types.CallToolResult:
    content = [types.TextContent(type="text", text=str(data["code"]))] if is_error else []
    return types.CallToolResult(content=content, structuredContent=data, isError=is_error)


async def serve() -> None:
    try:
        grants = TypeAdapter(dict[str, Scope]).validate_json(os.environ[GRANTS_ENV])
    except (KeyError, ValidationError):
        raise SystemExit("Missing or invalid validation grants") from None
    valid_scopes = {
        (session, actor)
        for session, scenario in SCENARIOS.items()
        for actor in (scenario.speaker_id, scenario.recipient_id)
    }
    if not grants or not set(grants.values()) <= valid_scopes:
        raise SystemExit("Unknown validation grant scope")

    server = create_server(grants)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(serve())
