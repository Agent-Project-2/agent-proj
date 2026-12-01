import json

import httpx
import httpx2

from .integration_transport import MODELS
from .llm import LiveProvider
from .scenario import SCENARIOS


def scripted_transport(
    provider: LiveProvider, *, skill: bool, share: bool, serial_reads: bool = True
):
    """Script responses at the SDK transport boundary, without using a provider key."""
    library = httpx2 if provider == "gemini" else httpx
    scenario = SCENARIOS["trust"]
    turns = (
        [[("get_npc_memory", {})], [("get_npc_relationship", {})]]
        if serial_reads
        else [[("get_npc_memory", {}), ("get_npc_relationship", {})]]
    )
    if skill:
        turns.append([("load_capability", {"id": "social-decision"})])
    turns.append(
        [
            (
                "submit_decision",
                {
                    "decision": "share" if share else "withhold",
                    "recipient_id": scenario.recipient_id if share else None,
                    "clue_id": scenario.clue_id if share else None,
                    "reason": "sufficient_trust" if share else "disclosure_risk",
                },
            )
        ]
    )
    index = 0

    async def respond(request):
        nonlocal index
        calls = turns[index]
        step = index + 1
        index += 1
        if provider == "gemini":
            body = {
                "modelVersion": MODELS[provider],
                "candidates": [
                    {
                        "content": {
                            "role": "model",
                            "parts": [
                                {
                                    "functionCall": {
                                        "name": name,
                                        "args": args,
                                        "id": f"fixture-{step}-{i}",
                                    }
                                }
                                for i, (name, args) in enumerate(calls)
                            ],
                        },
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 350 + 100 * step,
                    "candidatesTokenCount": 35,
                    "totalTokenCount": 385 + 100 * step,
                },
            }
        else:
            body = {
                "id": f"fixture-{step}",
                "object": "chat.completion",
                "created": 0,
                "model": MODELS[provider],
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "id": f"fixture-{step}-{i}",
                                    "type": "function",
                                    "function": {"name": name, "arguments": json.dumps(args)},
                                }
                                for i, (name, args) in enumerate(calls)
                            ],
                        },
                    }
                ],
                "usage": {
                    "prompt_tokens": 350 + 100 * step,
                    "completion_tokens": 35,
                    "total_tokens": 385 + 100 * step,
                },
            }
        return library.Response(200, json=body)

    return library.MockTransport(respond)
