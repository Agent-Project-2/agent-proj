import asyncio
import os
import signal
from tempfile import TemporaryFile

import pytest
from mcp import MCPError, types

from agent.runtime_validation.mcp_client import (
    call_tool,
    connect_stdio,
    fixture_parameters,
    request_share,
    run_demo,
)
from agent.runtime_validation.scenario import SCENARIOS


@pytest.fixture(scope="module")
def trace_and_state():
    report = asyncio.run(run_demo())
    entries = report["trace"]
    return (
        entries,
        {entry["step"]: entry["result"] for entry in entries if "step" in entry},
        report["state"],
    )


def test_stdio_handshake_lists_the_real_server_tools(trace_and_state):
    entries, calls, _ = trace_and_state

    assert entries[0]["method"] == "initialize"
    assert entries[0]["protocol_version"] == "2025-11-25"
    assert entries[0]["server"] == "agent-runtime-validation"
    assert entries[1] == {
        "method": "tools/list",
        "tools": [
            "get_npc_memory",
            "get_npc_relationship",
            "request_information_share",
            "get_case_record",
        ],
    }
    assert calls["sender_memory"]["npc_id"] == "test_keeper"
    assert len(calls["sender_memory"]["memories"]) == 2
    assert calls["trust_relationship"]["trust"] == 85
    assert calls["trust_relationship"]["pressure"] == 10


def test_approved_transfer_adds_one_memory_with_source_and_replay_is_idempotent(trace_and_state):
    _, calls, state = trace_and_state
    applied = calls["approved_share"]
    replay = calls["duplicate_share"]
    before = state["trust_receiver_before"]["memories"]
    after = state["trust_receiver_after"]["memories"]

    assert applied == {"kind": "ok", "status": "applied", "event_id": "trust_share_1"}
    assert replay == {**applied, "status": "replayed"}
    assert len(before) == 1
    assert after == [
        *before,
        {
            "memory_id": "memory_trust_share_1",
            "clue_id": "test_warehouse_log",
            "source_npc_id": "test_keeper",
            "origin_event_id": calls["sender_memory"]["memories"][0]["origin_event_id"],
            "received_event_id": applied["event_id"],
        },
    ]
    assert calls["receiver_after_share"] == calls["receiver_after_rejections"]


@pytest.mark.parametrize(
    ("step", "code"),
    [
        ("conflicting_replay", "request_conflict"),
        ("foreign_memory", "memory_forbidden"),
        ("foreign_session", "session_forbidden"),
        ("missing_grant", "unauthorized"),
        ("invalid_grant", "unauthorized"),
        ("unauthorized_share", "share_forbidden"),
        ("missing_npc", "npc_not_found"),
        ("missing_memory_npc", "npc_not_found"),
        ("invalid_argument", "invalid_arguments"),
        ("spoofed_actor", "invalid_arguments"),
        ("private_clue", "clue_forbidden"),
        ("illegal_fact_argument", "invalid_arguments"),
    ],
)
def test_server_rejects_invalid_or_unauthorized_wire_requests(trace_and_state, step, code):
    _, calls, _ = trace_and_state

    assert calls[step] == {"kind": "tool_error", "code": code}


def test_pressure_keeps_receiver_memory_and_fixed_case_unchanged(trace_and_state):
    _, calls, state = trace_and_state

    assert calls["pressure_relationship"]["trust"] == 25
    assert calls["pressure_relationship"]["pressure"] == 90
    assert calls["pressure_share"] == {"kind": "tool_error", "code": "disclosure_withheld"}
    assert state["pressure_receiver_before"] == state["pressure_receiver_after"]
    assert calls["write_case_fact"] == {
        "kind": "rpc_error",
        "rpc_code": types.INVALID_PARAMS,
        "code": "unknown_tool",
    }
    assert (
        state["case_before"]
        == state["case_after"]
        == {
            "kind": "ok",
            "fact_id": "test_case_closed_gate",
            "recorded_time": "21:10",
        }
    )


def test_spawn_failure_and_closed_connection_withhold(trace_and_state):
    _, calls, _ = trace_and_state
    fallback = {"kind": "fallback", "status": "withheld", "code": "mcp_unavailable"}

    assert calls["failed_server_start"] == {**fallback, "application": "not_sent"}
    assert calls["after_server_shutdown"] == {**fallback, "application": "unknown"}


def test_unexpected_stdio_server_exit_withholds_without_retry():
    async def exercise():
        parameters, grants = fixture_parameters()
        script = (
            "import asyncio, os, sys\n"
            "from agent.runtime_validation.mcp_server import serve\n"
            "print(os.getpid(), file=sys.stderr, flush=True)\n"
            "asyncio.run(serve())\n"
        )
        parameters = parameters.model_copy(update={"args": ["-c", script]})
        scenario = SCENARIOS["trust"]
        with TemporaryFile(mode="w+", encoding="utf-8") as errlog:
            async with connect_stdio(parameters, errlog=errlog) as connection:
                assert connection is not None
                errlog.seek(0)
                os.kill(int(errlog.readline()), signal.SIGTERM)
                with pytest.raises(MCPError) as error:
                    await connection.session.send_ping()
                assert error.value.code == types.CONNECTION_CLOSED

                result = await request_share(
                    connection,
                    {
                        "game_session_id": "trust",
                        "request_id": "request_after_exit",
                        "recipient_id": scenario.recipient_id,
                        "clue_id": scenario.clue_id,
                    },
                    grants[("trust", scenario.speaker_id)],
                )
        return result

    assert asyncio.run(exercise()) == {
        "kind": "fallback",
        "status": "withheld",
        "code": "mcp_unavailable",
        "application": "unknown",
    }


def test_concurrent_duplicate_requests_over_stdio_apply_once():
    async def exercise():
        parameters, grants = fixture_parameters()
        scenario = SCENARIOS["trust"]
        args = {
            "game_session_id": "trust",
            "request_id": "concurrent",
            "recipient_id": scenario.recipient_id,
            "clue_id": scenario.clue_id,
        }
        async with connect_stdio(parameters) as connection:
            assert connection is not None
            grant = grants[("trust", scenario.speaker_id)]
            first, second = await asyncio.gather(
                request_share(connection, args, grant), request_share(connection, args, grant)
            )
            receiver = await call_tool(
                connection,
                "get_npc_memory",
                {"game_session_id": "trust", "npc_id": scenario.recipient_id},
                grants[("trust", scenario.recipient_id)],
            )
        return first, second, receiver

    first, second, receiver = asyncio.run(exercise())
    assert {first["status"], second["status"]} == {"applied", "replayed"}
    assert first["event_id"] == second["event_id"]
    assert len(receiver["memories"]) == 2
