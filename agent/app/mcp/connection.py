"""Official MCP SDK stdio connection shared by the runtime and diagnostics."""

import sys
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import TextIO

from mcp import ClientSession, MCPError, StdioServerParameters, stdio_client, types

TRANSPORT_ERRORS = {types.CONNECTION_CLOSED, types.REQUEST_TIMEOUT}


@dataclass(frozen=True)
class Connection:
    session: ClientSession
    initialized: types.InitializeResult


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
