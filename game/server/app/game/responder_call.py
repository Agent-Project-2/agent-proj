"""면담 응답기를 쓰기 잠금 밖에서 부르는 공통 단계(서버·계약 차이 1-4).

HTTP `POST /api/actions`와 MCP `present_evidence`가 같은 순서를 쓴다.

1. 잠금 안에서 `InterviewCapture`를 응답기로 넘겨 행동을 검증하고 면담 문맥만 받아 둔다. 이 세션은 저장하지 않는다.
2. `ask_responder`로 응답기를 잠금 밖에서 제한 시간 안에 부른다. 코루틴을 돌려주면 그것도 기다린다.
3. 다시 잠금 안에서 최신 세션으로 같은 행동을 검증하고 `answer_for`를 넘긴다. 새 면담 문맥이 처음과
   같을 때만 응답을 적용하고, 다르면 응답 없음(`RESPONSE_UNAVAILABLE`, `not_sent`)이 된다.
"""

import asyncio
import inspect
from collections.abc import Callable
from typing import Any

from app.game.session import Responder

# 면담 응답기 전체 제한 시간(#16·#76 합의 5초).
INTERVIEW_TIMEOUT_SECONDS = 5.0


class InterviewCapture:
    """첫 검증에서 면담 문맥만 받아 두는 응답기. 응답하지 않으므로 이 단계는 반영되지 않는다."""

    def __init__(self) -> None:
        self.contexts: list[dict[str, Any]] = []

    def __call__(self, context: dict[str, Any]) -> None:
        self.contexts.append(context)

    @property
    def asked(self) -> dict[str, Any] | None:
        return self.contexts[0] if self.contexts else None


async def ask_responder(
    responder: Responder, context: dict[str, Any], timeout: float = INTERVIEW_TIMEOUT_SECONDS
) -> Any:
    """응답기를 잠금 밖, 이벤트 루프 밖에서 제한 시간 안에 부른다. 장애·시간 초과는 None이다."""

    async def call() -> Any:
        reply = await asyncio.to_thread(responder, context)
        return await reply if inspect.isawaitable(reply) else reply

    try:
        return await asyncio.wait_for(call(), timeout)
    except Exception:  # noqa: BLE001 - 응답기 장애·시간 초과는 상태를 바꾸지 않는 실패
        return None


def answer_for(asked: dict[str, Any], reply: Any) -> Callable[[dict[str, Any]], Any]:
    """처음 받은 문맥과 같은 문맥에만 응답을 돌려주는 응답기."""

    def answer(context: dict[str, Any]) -> Any:
        return reply if context == asked else None

    return answer
