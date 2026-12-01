import json
import os
import signal
from contextlib import asynccontextmanager
from dataclasses import dataclass
from tempfile import TemporaryFile

import anyio
import httpx
import httpx2
from mcp import ClientSession, MCPError, StdioServerParameters, stdio_client, types
from pydantic_ai.workspaces import LocalWorkspaceBackend

from .llm import FREE_MODELS, LiveProvider
from .llm_providers import PydanticAiProvider
from .mcp_client import Connection, connect_stdio


class UnreadableSkillWorkspace(LocalWorkspaceBackend):
    async def read_bytes(self, path: str) -> bytes:
        if path.endswith("/SKILL.md"):
            raise PermissionError("fixture skill read failure")
        return await super().read_bytes(path)


@dataclass
class MockHttp:
    provider: LiveProvider
    fault: str
    attempts: int = 0
    skill_rule_seen: bool = False

    def adapter(self, output: dict[str, object]) -> PydanticAiProvider:
        library = httpx2 if self.provider == "gemini" else httpx

        async def send(request):
            self.attempts += 1
            self.skill_rule_seen = b"disclosure_risk >= 50" in request.content
            if self.fault == "sdk_network":
                raise library.ConnectError("fixture connection failure")
            if self.fault == "sdk_timeout":
                raise library.ReadTimeout("fixture read timeout")
            if status := {"sdk_auth": 401, "sdk_429": 429, "sdk_503": 503}.get(self.fault):
                return library.Response(
                    status, json={"error": {"code": status, "message": "fixture"}}
                )
            if self.fault == "sdk_bad_json":
                return library.Response(200, content=b"{invalid JSON")

            text = json.dumps(output)
            model = FREE_MODELS[self.provider][0]
            if self.provider == "gemini":
                body = {
                    "modelVersion": model,
                    "candidates": [
                        {"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 450,
                        "candidatesTokenCount": 50,
                        "totalTokenCount": 500,
                    },
                }
            else:
                body = {
                    "id": "fixture",
                    "object": "chat.completion",
                    "created": 0,
                    "model": model,
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": text},
                        }
                    ],
                    "usage": {"prompt_tokens": 450, "completion_tokens": 50, "total_tokens": 500},
                }
            return library.Response(200, json=body)

        return PydanticAiProvider(self.provider, transport=library.MockTransport(send))


@dataclass
class WireFault:
    mode: str
    dropped_acks: int = 0
    child_pid: int | None = None

    async def terminate(self, connection: Connection) -> None:
        assert self.child_pid is not None
        os.kill(self.child_pid, signal.SIGTERM)
        try:
            await connection.session.send_ping()
        except MCPError as exc:
            if exc.code != types.CONNECTION_CLOSED:
                raise
        else:
            raise RuntimeError("Fixture server did not close after SIGTERM")

    @asynccontextmanager
    async def connect(self, parameters: StdioServerParameters):
        if self.mode == "mcp_start":
            parameters = StdioServerParameters(
                command=f"{parameters.command}.missing-resilience-fixture"
            )
        if self.mode == "mcp_exit":
            # This is the real fixture server, with its PID emitted only to a test-owned stderr file.
            launcher = (
                "import asyncio, os, sys\n"
                "from agent.runtime_validation.mcp_server import serve\n"
                "print(os.getpid(), file=sys.stderr, flush=True)\n"
                "asyncio.run(serve())\n"
            )
            parameters = parameters.model_copy(update={"args": ["-c", launcher]})
            with TemporaryFile(mode="w+", encoding="utf-8") as errlog:
                async with connect_stdio(parameters, errlog=errlog) as connection:
                    if connection is not None:
                        errlog.seek(0)
                        self.child_pid = int(errlog.readline())
                    yield connection
        elif self.mode == "mcp_ack_lost":
            async with self._drop_ack(parameters) as connection:
                yield connection
        else:
            async with connect_stdio(parameters) as connection:
                yield connection

    @asynccontextmanager
    async def _drop_ack(self, parameters: StdioServerParameters):
        async with stdio_client(parameters) as (read, write):
            output, filtered = anyio.create_memory_object_stream(0)

            async def forward():
                async with output:
                    async for item in read:
                        if not isinstance(item, Exception):
                            message = item.message
                            if isinstance(message, types.JSONRPCResponse):
                                data = message.result.get("structuredContent")
                                if isinstance(data, dict) and data.get("status") == "applied":
                                    self.dropped_acks += 1
                                    continue
                        await output.send(item)

            async with anyio.create_task_group() as group, filtered:
                group.start_soon(forward)
                async with ClientSession(filtered, write, read_timeout_seconds=1.5) as session:
                    yield Connection(session, await session.initialize())
                group.cancel_scope.cancel()
