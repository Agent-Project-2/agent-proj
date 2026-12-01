from asyncio import timeout

import httpx
import httpx2
from pydantic_ai.exceptions import (
    ModelAPIError,
    ModelAuthenticationError,
    ModelEmptyResponseError,
    ModelHTTPError,
    ModelInvalidResponseError,
    ModelQuotaExceededError,
    ModelRateLimitError,
    ModelRequestTimeout,
    ModelTimeoutError,
    UserError,
)
from pydantic_ai.messages import ModelRequest, UserPromptPart
from pydantic_ai.models import ModelRequestParameters
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.models.groq import GroqModel
from pydantic_ai.output import OutputObjectDefinition
from pydantic_ai.providers.google import GoogleProvider
from pydantic_ai.providers.groq import GroqProvider

from .llm import CallBudget, Error, LiveProvider, LlmRequestError, TokenUsage

HOSTS = {"gemini": "generativelanguage.googleapis.com", "groq": "api.groq.com"}


def read_token_usage(provider: LiveProvider, payload: dict[str, object]) -> TokenUsage:
    def count(name: str) -> int | None:
        value = usage.get(name)
        return value if type(value) is int and value >= 0 else None

    usage = payload.get("usageMetadata" if provider == "gemini" else "usage")
    if not isinstance(usage, dict):
        return TokenUsage()
    if provider == "gemini":
        input_tokens = count("promptTokenCount")
        candidates = count("candidatesTokenCount")
        thoughts = count("thoughtsTokenCount")
        output_tokens = candidates + (thoughts or 0) if candidates is not None else None
        total = count("totalTokenCount")
    else:
        input_tokens = count("prompt_tokens")
        output_tokens = count("completion_tokens")
        total = count("total_tokens")
    if total is None and input_tokens is not None and output_tokens is not None:
        total = input_tokens + output_tokens
    return TokenUsage(input_tokens, output_tokens, total)


def classify_api_error(exc: ModelAPIError) -> Error:
    if isinstance(exc, (ModelTimeoutError, ModelRequestTimeout)):
        return Error.TIMEOUT
    if isinstance(exc, (ModelRateLimitError, ModelQuotaExceededError)):
        return Error.RATE_LIMIT
    if isinstance(exc, ModelAuthenticationError) or exc.provider_error_code == "API_KEY_INVALID":
        return Error.AUTHENTICATION
    if isinstance(exc, (ModelEmptyResponseError, ModelInvalidResponseError)):
        return Error.INVALID_OUTPUT
    if isinstance(exc, ModelHTTPError):
        if exc.status_code in (401, 403):
            return Error.AUTHENTICATION
        if exc.status_code in (408, 504):
            return Error.TIMEOUT
        if exc.status_code == 429:
            return Error.RATE_LIMIT
        if exc.provider_error_code == "json_validate_failed":
            return Error.INVALID_OUTPUT
    return Error.API


class PydanticAiProvider:
    def __init__(
        self,
        provider: LiveProvider,
        *,
        transport: httpx.AsyncBaseTransport | httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self.provider = provider
        self.transport = transport

    async def generate(
        self,
        *,
        model: str,
        api_key: str,
        prompt: str,
        schema: dict[str, object],
        budget: CallBudget,
        timeout_seconds: float,
    ) -> str | None:
        host = HOSTS[self.provider]
        base_url = f"https://{host}"
        blocked: LlmRequestError | None = None

        async def before_request(request: httpx.Request | httpx2.Request) -> None:
            nonlocal blocked
            try:
                if (
                    request.method != "POST"
                    or request.url.scheme != "https"
                    or request.url.host != host
                    or request.url.port not in (None, 443)
                ):
                    raise LlmRequestError(Error.ENDPOINT)
                budget.reserve(len(await request.aread()))
            except LlmRequestError as exc:
                blocked = exc
                raise

        async def after_response(response: httpx.Response | httpx2.Response) -> None:
            nonlocal blocked
            if response.is_success:
                await response.aread()
                try:
                    payload = response.json()
                    if not isinstance(payload, dict):
                        raise ValueError("expected a JSON object")
                except ValueError:
                    blocked = LlmRequestError(Error.INVALID_OUTPUT)
                    raise blocked from None
                budget.record_usage(read_token_usage(self.provider, payload))

        settings = {
            "max_tokens": budget.max_output_tokens,
            "max_retries": 0,
            "timeout": timeout_seconds,
            "temperature": 0,
            "thinking": False,
        }
        parameters = ModelRequestParameters(
            output_mode="native",
            output_object=OutputObjectDefinition(
                # Groq strict mode requires every property to be required.
                name="npc_decision",
                json_schema=schema,
                strict=False,
            ),
        )
        hooks = {"request": [before_request], "response": [after_response]}
        client_type = httpx2.AsyncClient if self.provider == "gemini" else httpx.AsyncClient
        try:
            async with (
                timeout(timeout_seconds),
                client_type(
                    timeout=timeout_seconds,
                    follow_redirects=False,
                    event_hooks=hooks,
                    transport=self.transport,
                ) as client,
            ):
                if self.provider == "gemini":
                    adapter = GoogleModel(
                        model,
                        provider=GoogleProvider(
                            api_key=api_key, base_url=base_url, http_client=client
                        ),
                    )
                else:
                    adapter = GroqModel(
                        model,
                        provider=GroqProvider(
                            api_key=api_key, base_url=base_url, http_client=client
                        ),
                    )
                response = await adapter.request(
                    [ModelRequest(parts=[UserPromptPart(prompt)])], settings, parameters
                )
                if response.finish_reason in {"length", "content_filter"}:
                    raise LlmRequestError(Error.INVALID_OUTPUT)
                return response.text
        except (TimeoutError, httpx.TimeoutException, httpx2.TimeoutException):
            raise LlmRequestError(Error.TIMEOUT) from None
        except ModelAPIError as exc:
            # Groq can wrap a request-hook exception as a connection error.
            raise blocked or LlmRequestError(classify_api_error(exc)) from None
        except (UserError, httpx.HTTPError, httpx2.HTTPError):
            raise blocked or LlmRequestError(Error.API) from None
