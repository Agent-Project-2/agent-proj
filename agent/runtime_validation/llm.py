from dataclasses import dataclass, field
from enum import StrEnum
from os import environ
from time import perf_counter
from typing import Literal, Protocol

from pydantic import BaseModel, Field, ValidationError

from agent.app.skills.model import GEMINI_MODEL

from .scenario import Decision, Scenario

LiveProvider = Literal["gemini", "groq"]

FREE_MODELS: dict[LiveProvider, tuple[str, ...]] = {
    "gemini": (GEMINI_MODEL, "gemini-3.1-flash-lite"),
    "groq": ("openai/gpt-oss-20b", "openai/gpt-oss-120b"),
}
KEY_VARIABLES = {"gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY"}


class RunSettings(BaseModel):
    provider: Literal["rules", "gemini", "groq"] = "rules"
    model: str | None = None
    allow_live: bool = False
    free_tier_confirmed: bool = False
    max_requests: int = Field(default=2, ge=0)
    max_total_tokens: int = Field(default=4096, ge=0)
    max_output_tokens: int = Field(default=1024, gt=0)
    timeout_seconds: float = Field(default=15, gt=0, allow_inf_nan=False)

    @classmethod
    def from_env(cls) -> "RunSettings":
        fields = {
            name: environ[key]
            for name in cls.model_fields
            if (key := f"RUNTIME_VALIDATION_{name.upper()}") in environ
        }
        return cls.model_validate(fields)


class Error(StrEnum):
    LIVE_DISABLED = "live_disabled"
    MISSING_API_KEY = "missing_api_key"
    FREE_TIER_UNCONFIRMED = "free_tier_unconfirmed"
    MODEL_NOT_ALLOWED = "model_not_allowed"
    REQUEST_BUDGET = "request_budget_exceeded"
    TOKEN_BUDGET = "token_budget_exceeded"
    AUTHENTICATION = "authentication_error"
    RATE_LIMIT = "rate_limited"
    TIMEOUT = "timeout"
    API = "api_error"
    ENDPOINT = "unexpected_endpoint"
    INVALID_OUTPUT = "invalid_structured_output"


class LlmRequestError(Exception):
    def __init__(self, error: Error):
        super().__init__(error.value)
        self.error = error


@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


@dataclass
class CallBudget:
    max_requests: int
    max_total_tokens: int
    max_output_tokens: int
    reserved_tokens: int = field(default=0, init=False)
    _attempts: list[TokenUsage] = field(default_factory=list, init=False)

    @property
    def requests(self) -> int:
        return len(self._attempts)

    def reserve(self, payload_size: int) -> None:
        if self.requests >= self.max_requests:
            raise LlmRequestError(Error.REQUEST_BUDGET)
        # Count the entire serialized request in UTF-8 bytes as a conservative input estimate.
        # Reserve extra room for provider framing and charge the full output cap per attempt.
        reservation = payload_size + 64 + self.max_output_tokens
        if self.reserved_tokens + reservation > self.max_total_tokens:
            raise LlmRequestError(Error.TOKEN_BUDGET)
        self.reserved_tokens += reservation
        self._attempts.append(TokenUsage())

    def record_usage(self, usage: TokenUsage) -> None:
        self._attempts[-1] = usage

    @property
    def usage(self) -> TokenUsage:
        def sum_known(values: list[int | None]) -> int | None:
            known = [value for value in values if value is not None]
            return sum(known) if known and len(known) == len(values) else None

        return TokenUsage(
            input_tokens=sum_known([item.input_tokens for item in self._attempts]),
            output_tokens=sum_known([item.output_tokens for item in self._attempts]),
            total_tokens=sum_known([item.total_tokens for item in self._attempts]),
        )

    def check_reported_usage(self) -> None:
        reported_total = sum(
            max(item.total_tokens or 0, (item.input_tokens or 0) + (item.output_tokens or 0))
            for item in self._attempts
        )
        if reported_total > self.max_total_tokens or any(
            (item.output_tokens or 0) > self.max_output_tokens for item in self._attempts
        ):
            raise LlmRequestError(Error.TOKEN_BUDGET)


class Provider(Protocol):
    async def generate(
        self,
        *,
        model: str,
        api_key: str,
        prompt: str,
        schema: dict[str, object],
        budget: CallBudget,
        timeout_seconds: float,
    ) -> str | None: ...


class RunResult(BaseModel):
    provider: str
    model: str | None
    decision: Decision
    source: Literal["llm", "rules"]
    requests: int
    reserved_tokens: int
    usage: TokenUsage
    latency_ms: float | None
    cost_usd: float | None = None
    error: Error | None = None


async def decide(
    settings: RunSettings,
    scenario: Scenario,
    provider: Provider | None,
    api_key: str | None,
    *,
    budget: CallBudget | None = None,
    prompt: str | None = None,
) -> RunResult:
    if budget is None:
        budget = CallBudget(
            settings.max_requests, settings.max_total_tokens, settings.max_output_tokens
        )
    model = None
    error = None
    latency_ms = None
    decision = None
    if settings.provider != "rules":
        allowed = FREE_MODELS[settings.provider]
        candidate = settings.model if settings.model is not None else allowed[0]
        if candidate in allowed:
            model = candidate
        if not settings.allow_live:
            error = Error.LIVE_DISABLED
        elif model is None:
            error = Error.MODEL_NOT_ALLOWED
        elif not settings.free_tier_confirmed:
            error = Error.FREE_TIER_UNCONFIRMED
        elif not api_key or not api_key.strip():
            error = Error.MISSING_API_KEY
        elif provider is None:
            error = Error.API
        else:
            started = perf_counter()
            try:
                raw = await provider.generate(
                    model=model,
                    api_key=api_key.strip(),
                    prompt=scenario.prompt() if prompt is None else prompt,
                    schema=Decision.model_json_schema(),
                    budget=budget,
                    timeout_seconds=settings.timeout_seconds,
                )
                budget.check_reported_usage()
                proposed = Decision.model_validate_json(raw or "")
                if not scenario.allows(proposed):
                    raise LlmRequestError(Error.INVALID_OUTPUT)
                decision = proposed
            except LlmRequestError as exc:
                error = exc.error
            except ValidationError:
                error = Error.INVALID_OUTPUT
            if budget.requests:
                latency_ms = round((perf_counter() - started) * 1000, 2)

    source = "llm" if decision is not None else "rules"
    if decision is None:
        decision = Decision(decision="withhold", reason="disclosure_risk")
    return RunResult(
        provider=settings.provider,
        model=model,
        decision=decision,
        source=source,
        requests=budget.requests,
        reserved_tokens=budget.reserved_tokens,
        usage=budget.usage,
        latency_ms=latency_ms,
        error=error,
    )
