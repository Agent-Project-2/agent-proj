import asyncio
import json

import httpx
import httpx2
import pytest

from agent.runtime_validation.llm import (
    FREE_MODELS,
    CallBudget,
    Error,
    LlmRequestError,
    RunSettings,
    TokenUsage,
    decide,
)
from agent.runtime_validation.llm_providers import HOSTS, PydanticAiProvider
from agent.runtime_validation.scenario import SCENARIOS, Decision

SCENARIO = SCENARIOS["trust"]
SHARE = {
    "decision": "share",
    "recipient_id": SCENARIO.recipient_id,
    "clue_id": SCENARIO.clue_id,
    "reason": "sufficient_trust",
}
WITHHOLD = {
    "decision": "withhold",
    "recipient_id": None,
    "clue_id": None,
    "reason": "high_pressure",
}
FAKE_KEY = "mock-key-for-local-transport"


def mock_provider(name, handler):
    library = httpx2 if name == "gemini" else httpx
    received = []

    async def send(request):
        received.append(request)
        return await handler(library, request)

    return PydanticAiProvider(name, transport=library.MockTransport(send)), received


def run(provider, *, scenario=SCENARIO, api_key=FAKE_KEY, **overrides):
    settings = RunSettings.model_validate(
        {"provider": provider.provider, "allow_live": True, "free_tier_confirmed": True} | overrides
    )
    return asyncio.run(decide(settings, scenario, provider, api_key))


def reply(name, text, *, usage=True, output_tokens=18):
    model = FREE_MODELS[name][0]
    if name == "gemini":
        message = {
            "modelVersion": model,
            "candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}],
        }
        if usage:
            message["usageMetadata"] = {
                "promptTokenCount": 110,
                "candidatesTokenCount": output_tokens - 2,
                "thoughtsTokenCount": 2,
                "totalTokenCount": 110 + output_tokens,
            }
        return message

    message = {
        "id": "mock-completion",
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
    }
    if usage:
        message["usage"] = {
            "prompt_tokens": 110,
            "completion_tokens": output_tokens,
            "total_tokens": 110 + output_tokens,
        }
    return message


@pytest.mark.parametrize("name", ["gemini", "groq"])
@pytest.mark.parametrize(
    ("scenario", "decision"), [(SCENARIO, SHARE), (SCENARIOS["pressure"], WITHHOLD)]
)
def test_both_adapters_send_the_same_prompt_and_decision_fields(name, scenario, decision):
    async def handler(library, request):
        return library.Response(200, json=reply(name, json.dumps(decision)))

    provider, received = mock_provider(name, handler)
    result = run(provider, scenario=scenario)

    assert result.decision == Decision.model_validate(decision)
    assert result.source == "llm"
    assert result.error is None
    assert result.model == FREE_MODELS[name][0]
    assert result.requests == len(received) == 1
    assert result.latency_ms is not None
    assert result.usage == TokenUsage(110, 18, 128)
    assert result.cost_usd is None
    assert FAKE_KEY not in result.model_dump_json()

    request = received[0]
    assert request.url.host == HOSTS[name]
    body = json.loads(request.content)
    if name == "gemini":
        assert request.headers["x-goog-api-key"] == FAKE_KEY
        assert request.url.path.endswith(f"/{result.model}:generateContent")
        assert body["contents"][0]["parts"][0]["text"] == scenario.prompt()
        config = body["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        assert config["maxOutputTokens"] == 1024
        schema = config["responseJsonSchema"]
    else:
        assert request.headers["authorization"] == f"Bearer {FAKE_KEY}"
        assert request.url.path == "/openai/v1/chat/completions"
        assert body["messages"][0]["content"] == scenario.prompt()
        assert body["model"] == result.model
        assert body["max_tokens"] == 1024
        assert body["response_format"]["json_schema"]["strict"] is False
        schema = body["response_format"]["json_schema"]["schema"]
        assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"decision", "reason"}
    assert set(schema["properties"]) == set(Decision.model_fields)


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        json.dumps(SHARE | {"extra_key": True}),
        json.dumps(SHARE | {"decision": "withhold"}),
        json.dumps(SHARE | {"decision": True}),
        json.dumps(SHARE | {"recipient_id": "unauthorized"}),
        json.dumps(SHARE | {"clue_id": "unauthorized"}),
        json.dumps(SHARE | {"reason": FAKE_KEY}),
    ],
)
def test_invalid_model_output_is_withheld_without_leaking_response(text):
    async def handler(library, request):
        return library.Response(200, json=reply("groq", text))

    provider, received = mock_provider("groq", handler)
    result = run(provider)

    assert result.source == "rules"
    assert result.error == Error.INVALID_OUTPUT
    assert result.decision.decision == "withhold" and result.decision.clue_id is None
    assert result.requests == len(received) == 1
    assert result.usage == TokenUsage(110, 18, 128)
    assert FAKE_KEY not in result.model_dump_json()


@pytest.mark.parametrize("name", ["gemini", "groq"])
@pytest.mark.parametrize(
    ("overrides", "api_key", "expected"),
    [
        ({"max_requests": 0}, FAKE_KEY, Error.REQUEST_BUDGET),
        ({"max_total_tokens": 1024}, FAKE_KEY, Error.TOKEN_BUDGET),
        ({}, None, Error.MISSING_API_KEY),
        ({"free_tier_confirmed": False}, FAKE_KEY, Error.FREE_TIER_UNCONFIRMED),
        ({"allow_live": False}, FAKE_KEY, Error.LIVE_DISABLED),
        ({"model": "unapproved-model"}, FAKE_KEY, Error.MODEL_NOT_ALLOWED),
    ],
)
def test_gates_and_budgets_block_transport(name, overrides, api_key, expected):
    async def handler(library, request):
        pytest.fail("the HTTP request should have been blocked")

    provider, received = mock_provider(name, handler)
    result = run(provider, api_key=api_key, **overrides)

    assert result.source == "rules"
    assert result.error == expected
    assert result.decision.decision == "withhold" and result.decision.recipient_id is None
    assert result.requests == result.reserved_tokens == len(received) == 0
    assert result.latency_ms is None
    assert result.usage == TokenUsage()


@pytest.mark.parametrize("name", ["gemini", "groq"])
@pytest.mark.parametrize(
    ("status", "expected"),
    [(401, Error.AUTHENTICATION), (429, Error.RATE_LIMIT), (503, Error.API)],
)
def test_sdk_http_errors_are_counted_once_and_do_not_retry(name, status, expected):
    async def handler(library, request):
        return library.Response(status, json={"error": {"code": status, "message": FAKE_KEY}})

    provider, received = mock_provider(name, handler)
    result = run(provider)

    assert result.source == "rules"
    assert result.error == expected
    assert result.requests == len(received) == 1
    assert result.usage == TokenUsage()
    assert result.cost_usd is None
    assert FAKE_KEY not in result.model_dump_json()


@pytest.mark.parametrize("name", ["gemini", "groq"])
def test_timeout_records_attempt_and_withholds(name):
    async def handler(library, request):
        raise library.ReadTimeout("mock timeout")

    provider, received = mock_provider(name, handler)
    result = run(provider)

    assert result.error == Error.TIMEOUT
    assert result.decision.decision == "withhold"
    assert result.requests == len(received) == 1
    assert result.latency_ms is not None


def test_gemini_invalid_key_in_http_400_is_an_authentication_error():
    async def handler(library, request):
        return library.Response(
            400,
            json={
                "error": {
                    "code": 400,
                    "message": "API key not valid",
                    "status": "INVALID_ARGUMENT",
                    "details": [
                        {
                            "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                            "reason": "API_KEY_INVALID",
                        }
                    ],
                }
            },
        )

    provider, _ = mock_provider("gemini", handler)
    assert run(provider).error == Error.AUTHENTICATION


def test_groq_structured_output_rejection_withholds():
    async def handler(library, request):
        return library.Response(
            400,
            json={"error": {"message": "mock rejection", "code": "json_validate_failed"}},
        )

    provider, received = mock_provider("groq", handler)
    result = run(provider)

    assert result.error == Error.INVALID_OUTPUT
    assert result.decision.decision == "withhold"
    assert result.requests == len(received) == 1


@pytest.mark.parametrize("name", ["gemini", "groq"])
def test_malformed_provider_response_is_withheld(name):
    async def handler(library, request):
        return library.Response(200, content=FAKE_KEY, headers={"Content-Type": "application/json"})

    provider, received = mock_provider(name, handler)
    result = run(provider)

    assert result.error == Error.INVALID_OUTPUT
    assert result.decision.decision == "withhold"
    assert result.requests == len(received) == 1
    assert FAKE_KEY not in result.model_dump_json()


@pytest.mark.parametrize("name", ["gemini", "groq"])
def test_adapters_do_not_follow_redirects(name):
    async def handler(library, request):
        return library.Response(307, headers={"Location": "https://different.example/"})

    provider, received = mock_provider(name, handler)
    result = run(provider)

    assert result.source == "rules"
    assert result.requests == len(received) == 1
    assert [request.url.host for request in received] == [HOSTS[name]]


def test_response_without_usage_keeps_counts_unknown():
    async def handler(library, request):
        return library.Response(200, json=reply("groq", json.dumps(SHARE), usage=False))

    provider, received = mock_provider("groq", handler)
    result = run(provider, model="openai/gpt-oss-120b")

    assert result.source == "llm"
    assert result.usage == TokenUsage()
    assert json.loads(received[0].content)["model"] == "openai/gpt-oss-120b"


def test_reported_token_overrun_withholds_and_keeps_measured_usage():
    async def handler(library, request):
        return library.Response(200, json=reply("gemini", json.dumps(SHARE), output_tokens=1100))

    provider, _ = mock_provider("gemini", handler)
    result = run(provider)

    assert result.error == Error.TOKEN_BUDGET
    assert result.decision.decision == "withhold"
    assert result.requests == 1
    assert result.usage == TokenUsage(110, 1100, 1210)


def test_budget_counts_previous_attempts_even_if_usage_was_unavailable():
    budget = CallBudget(max_requests=1, max_total_tokens=600, max_output_tokens=100)
    budget.reserve(300)

    with pytest.raises(LlmRequestError, match=Error.REQUEST_BUDGET):
        budget.reserve(0)

    assert budget.requests == 1
    assert budget.usage == TokenUsage()


def test_partial_usage_can_still_prove_a_token_overrun():
    budget = CallBudget(max_requests=1, max_total_tokens=600, max_output_tokens=100)
    budget.reserve(300)
    budget.record_usage(TokenUsage(input_tokens=601))

    with pytest.raises(LlmRequestError, match=Error.TOKEN_BUDGET):
        budget.check_reported_usage()


def test_rules_mode_withholds_offline():
    result = asyncio.run(decide(RunSettings(), SCENARIO, provider=None, api_key=None))

    assert result.source == "rules"
    assert result.error is None
    assert result.decision.decision == "withhold" and result.decision.clue_id is None
    assert result.requests == 0
