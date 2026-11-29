import json
from contextlib import contextmanager
from time import monotonic

from pydantic import ValidationError
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.exceptions import ModelInvalidResponseError
from pydantic_ai.messages import ToolCallPart

from .integration_transport import HttpMeter
from .scenario import Decision

READ_TOOLS = {"get_npc_memory", "get_npc_relationship"}
LOGGED_TOOLS = READ_TOOLS | {"load_capability", "submit_decision"}


class IntegrationDiagnostics(AbstractCapability[None]):
    """Observe the validation run without serializing model messages or exceptions."""

    def __init__(self, meter: HttpMeter) -> None:
        self.meter = meter
        self.timings: dict[str, list[float]] = {}
        self.issues: list[dict[str, object]] = []
        self.tool_calls: list[str] = []

    @contextmanager
    def measure(self, stage: str):
        started = monotonic()
        try:
            yield
        finally:
            duration = round((monotonic() - started) * 1000, 2)
            self.timings.setdefault(stage, []).append(duration)

    def record(self, stage: str, code: str, *, fields=(), field_states=None) -> None:
        item: dict[str, object] = {"stage": stage, "code": code}
        if fields:
            item["fields"] = sorted(fields)
        if field_states:
            item["field_states"] = field_states
        if item not in self.issues:
            self.issues.append(item)

    async def wrap_model_request(self, ctx, *, request_context, handler):
        self.meter.preparation_started = monotonic()
        attempts_before = len(self.meter.attempts)
        try:
            result = await handler(request_context)
        except (ValidationError, json.JSONDecodeError, ModelInvalidResponseError):
            if len(self.meter.attempts) == attempts_before:
                self.record("model_preparation", "sdk_request_preparation_failed")
            elif self.meter.attempts[-1].response_completed:
                self.record("sdk_response", "sdk_response_parse_failed")
            raise
        finally:
            self.meter.preparation_started = None
        declared = request_context.model_request_parameters.declared_tool_defs
        for part in result.parts:
            if isinstance(part, ToolCallPart):
                name = part.tool_name
                if name not in declared:
                    self.record("tool_dispatch", "unknown_tool")
                elif name in LOGGED_TOOLS:
                    self.tool_calls.append(name)
        return result

    async def wrap_tool_execute(self, ctx, *, call, tool_def, args, handler):
        if call.tool_name == "load_capability":
            with self.measure("skill_load"):
                return await handler(args)
        return await handler(args)

    async def on_tool_validate_error(self, ctx, *, call, tool_def, args, error):
        self.record("tool_arguments", "invalid_tool_arguments")
        raise error

    async def wrap_output_validate(self, ctx, *, output_context, output, handler):
        with self.measure("structured_validation"):
            return await handler(output)

    async def on_output_validate_error(self, ctx, *, output_context, output, error):
        if isinstance(error, ValidationError):
            details = error.errors(include_url=False, include_input=False)
            missing = {
                detail["loc"][0]
                for detail in details
                if detail["type"] == "missing"
                and detail["loc"]
                and detail["loc"][0] in Decision.model_fields
            }
            for detail in details:
                kind = detail["type"]
                if kind == "missing":
                    self.record("structured_validation", "missing_required_fields", fields=missing)
                elif kind == "share_target_missing":
                    states = detail.get("ctx", {}).get("field_states", {})
                    self.record(
                        "structured_validation",
                        "missing_share_targets",
                        field_states={
                            name: states[name]
                            for name in ("recipient_id", "clue_id")
                            if states.get(name) in ("omitted", "null")
                        },
                    )
                elif kind == "decision_conflict":
                    self.record("structured_validation", "decision_conflict")
                elif kind in {"json_invalid", "dict_type", "model_type"}:
                    self.record("tool_arguments", "invalid_tool_arguments")
                else:
                    self.record("structured_validation", "invalid_decision_fields")
        raise error

    def model_failure(self) -> str:
        if self.issues:
            return str(self.issues[-1]["code"])
        if self.meter.attempts:
            attempt = self.meter.attempts[-1]
            if attempt.invalid_response_json:
                self.record("sdk_response", "sdk_response_parse_failed")
                return "sdk_response_parse_failed"
            if attempt.finish_reason not in (None, "STOP", "stop", "tool_calls", "function_call"):
                self.record("provider_finish", "provider_terminated")
                return "provider_terminated"
        self.record("agent_output", "unclassified_agent_output")
        return "unclassified_agent_output"
