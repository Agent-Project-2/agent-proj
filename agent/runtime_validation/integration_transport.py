import json
from dataclasses import dataclass, field
from time import monotonic

import httpx
import httpx2
from pydantic import BaseModel, Field
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.models.groq import GroqModel
from pydantic_ai.providers.google import GoogleProvider
from pydantic_ai.providers.groq import GroqProvider

from .llm import FREE_MODELS, LiveProvider, TokenUsage
from .llm_providers import HOSTS, read_token_usage

REQUESTS_PER_RUN = 4
TOKENS_PER_RUN = 24_000
OUTPUT_LIMIT = 1024
RUN_SECONDS = 30
MODELS = {provider: names[0] for provider, names in FREE_MODELS.items()}
TEXT_PRICES = {"gemini": (0.30, 2.50), "groq": (0.075, 0.30)}  # USD per million, standard uncached
PRICE_DATE = "2026-11-29"
FINISH_REASONS = {
    "STOP",
    "MAX_TOKENS",
    "SAFETY",
    "RECITATION",
    "MALFORMED_FUNCTION_CALL",
    "UNEXPECTED_TOOL_CALL",
    "TOO_MANY_TOOL_CALLS",
    "OTHER",
    "BLOCKLIST",
    "PROHIBITED_CONTENT",
    "SPII",
    "MISSING_THOUGHT_SIGNATURE",
    "stop",
    "length",
    "tool_calls",
    "content_filter",
    "function_call",
}


class LiveQuota(BaseModel):
    rpm: int = Field(gt=0)
    tpm: int = Field(gt=0)
    rpd: int = Field(gt=0)
    tpd: int | None = Field(default=None, gt=0)


class IntegrationStopError(Exception):
    pass


@dataclass
class Attempt:
    started: float
    reserved: int
    skill_catalog: bool
    skill_marker_count: int
    request_bytes: int
    preparation_ms: float | None
    latency_ms: float | None = None
    response_completed: bool = False
    http_status: int | None = None
    response_model: str | None = None
    usage: TokenUsage = field(default_factory=TokenUsage)
    finish_reason: str | None = None
    invalid_response_json: bool = False

    @property
    def skill_in_context(self) -> bool:
        return self.skill_marker_count > 0

    @property
    def accounted_tokens(self) -> int:
        if self.usage.total_tokens is None:
            return self.reserved
        return max(
            self.usage.total_tokens,
            (self.usage.input_tokens or 0) + (self.usage.output_tokens or 0),
        )

    def report(self) -> dict[str, object]:
        return {
            "latency_ms": self.latency_ms,
            "response_completed": self.response_completed,
            "request_preparation_ms": self.preparation_ms,
            "request_bytes": self.request_bytes,
            "http_status": self.http_status,
            "response_model_id": self.response_model,
            "finish_reason": self.finish_reason,
            "reserved_tokens": self.reserved,
            "skill_catalog_visible": self.skill_catalog,
            "skill_in_context": self.skill_in_context,
            "skill_marker_count": self.skill_marker_count,
            "input_tokens": self.usage.input_tokens,
            "output_tokens": self.usage.output_tokens,
            "total_tokens": self.usage.total_tokens,
        }


@dataclass
class TrialBudget:
    max_requests: int
    quota: LiveQuota | None = None
    attempts: list[Attempt] = field(default_factory=list)


class HttpMeter:
    def __init__(self, provider: LiveProvider, trial: TrialBudget):
        self.provider = provider
        self.trial = trial
        self.attempts: list[Attempt] = []
        self.blocked: str | None = None
        self.blocked_reservation: int | None = None
        self.preparation_started: float | None = None

    def stop(self, cause: str) -> None:
        self.blocked = cause
        raise IntegrationStopError(cause)

    async def before_request(self, request: httpx.Request | httpx2.Request) -> None:
        name = MODELS[self.provider]
        url = request.url
        if (
            request.method != "POST"
            or url.scheme != "https"
            or url.host != HOSTS[self.provider]
            or url.port not in (None, 443)
        ):
            self.stop("provider_endpoint_blocked")
        body = await request.aread()
        if self.provider == "gemini":
            if url.path != f"/v1beta/models/{name}:generateContent":
                self.stop("provider_endpoint_blocked")
        elif url.path != "/openai/v1/chat/completions" or json.loads(body).get("model") != name:
            self.stop("provider_endpoint_blocked")

        estimate = len(body) + 64 + OUTPUT_LIMIT
        if (
            len(self.attempts) >= REQUESTS_PER_RUN
            or len(self.trial.attempts) >= self.trial.max_requests
        ):
            self.stop("request_budget_exceeded")
        if sum(item.accounted_tokens for item in self.attempts) + estimate > TOKENS_PER_RUN:
            self.blocked_reservation = estimate
            self.stop("token_budget_exceeded")
        now = monotonic()
        quota = self.trial.quota
        if quota is not None:
            minute = [item for item in self.trial.attempts if now - item.started < 60]
            if len(minute) >= quota.rpm or len(self.trial.attempts) >= quota.rpd:
                self.stop("verified_request_headroom_exhausted")
            if sum(item.accounted_tokens for item in minute) + estimate > quota.tpm or (
                quota.tpd is not None
                and sum(item.accounted_tokens for item in self.trial.attempts) + estimate
                > quota.tpd
            ):
                self.blocked_reservation = estimate
                self.stop("verified_token_headroom_exhausted")
        attempt = Attempt(
            now,
            estimate,
            b"social-decision" in body and b"load_capability" in body,
            body.count(b"disclosure_risk >= 50"),
            len(body),
            round((now - self.preparation_started) * 1000, 2)
            if self.preparation_started is not None
            else None,
        )
        request.extensions["runtime_validation_attempt"] = attempt
        self.attempts.append(attempt)
        self.trial.attempts.append(attempt)

    async def after_response(self, response: httpx.Response | httpx2.Response) -> None:
        attempt = response.request.extensions["runtime_validation_attempt"]
        attempt.http_status = response.status_code
        await response.aread()
        attempt.latency_ms = round((monotonic() - attempt.started) * 1000, 2)
        attempt.response_completed = True
        if response.is_success:
            try:
                payload = response.json()
            except ValueError:
                payload = None
            attempt.invalid_response_json = not isinstance(payload, dict)
            if isinstance(payload, dict):
                is_gemini = self.provider == "gemini"
                candidates = payload.get("candidates" if is_gemini else "choices")
                if isinstance(candidates, list) and candidates and isinstance(candidates[0], dict):
                    finish = candidates[0].get("finishReason" if is_gemini else "finish_reason")
                    if isinstance(finish, str):
                        attempt.finish_reason = finish if finish in FINISH_REASONS else "other"
                attempt.usage = read_token_usage(self.provider, payload)
                model = payload.get("modelVersion" if is_gemini else "model")
                if model == MODELS[self.provider]:
                    attempt.response_model = MODELS[self.provider]
                if (attempt.usage.output_tokens or 0) > OUTPUT_LIMIT or sum(
                    item.accounted_tokens for item in self.attempts
                ) > TOKENS_PER_RUN:
                    self.stop("reported_usage_over_budget")

    def client(self, transport):
        client_type = httpx2.AsyncClient if self.provider == "gemini" else httpx.AsyncClient
        return client_type(
            timeout=RUN_SECONDS,
            follow_redirects=False,
            transport=transport,
            event_hooks={"request": [self.before_request], "response": [self.after_response]},
        )

    def model(self, key, client):
        url = f"https://{HOSTS[self.provider]}"
        if self.provider == "gemini":
            return GoogleModel(
                MODELS[self.provider],
                provider=GoogleProvider(api_key=key, base_url=url, http_client=client),
            )
        return GroqModel(
            MODELS[self.provider],
            provider=GroqProvider(api_key=key, base_url=url, http_client=client),
        )

    def report(self) -> dict[str, object]:
        def total(field: str) -> int | None:
            values = [getattr(attempt.usage, field) for attempt in self.attempts]
            return sum(values) if values and None not in values else None

        for attempt in self.attempts:
            if attempt.latency_ms is None:
                attempt.latency_ms = round((monotonic() - attempt.started) * 1000, 2)
        input_tokens = total("input_tokens")
        output_tokens = total("output_tokens")
        estimate = None
        if input_tokens is not None and output_tokens is not None:
            price_in, price_out = TEXT_PRICES[self.provider]
            estimate = round((input_tokens * price_in + output_tokens * price_out) / 1_000_000, 9)
        after_skill = [item for item in self.attempts if item.skill_in_context]
        known = [item.usage.total_tokens for item in after_skill]
        return {
            "http_attempts": [item.report() for item in self.attempts],
            "http_calls": len(self.attempts),
            "http_responses": sum(item.http_status is not None for item in self.attempts),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total("total_tokens"),
            "calls_with_skill_context": len(after_skill),
            "tokens_on_calls_with_skill_context": sum(known) if None not in known else None,
            "locally_accounted_tokens": sum(item.accounted_tokens for item in self.attempts),
            "blocked_token_reservation": self.blocked_reservation,
            "estimated_standard_usd": estimate,
            "actual_billed_usd": None,
        }
