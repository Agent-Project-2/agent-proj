"""Gemini adapter shared with the runtime validation harness."""

import httpx2
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.google import GoogleProvider

GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_HOST = "generativelanguage.googleapis.com"


def gemini_model(api_key: str, client: httpx2.AsyncClient) -> GoogleModel:
    return GoogleModel(
        GEMINI_MODEL,
        provider=GoogleProvider(
            api_key=api_key, base_url=f"https://{GEMINI_HOST}", http_client=client
        ),
    )
