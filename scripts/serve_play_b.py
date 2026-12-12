"""B 측 브라우저 플레이 검증(#8 2-13, #17 4-3, #19 4-8)용 제품 서버를 고정 모델로 띄운다.

A의 제품 조립(`agent.app.play.product_app`)·실제 HTTP 라우트·CASE 01 원본·실제 SQLite와 화면 파일을
그대로 쓰고, 모델만 아래 규칙을 따르는 고정 함수로 바꾼다(외부 모델 호출 0회).

- 면담: 설득 문장에 "사실대로"가 있으면 그 주민의 공식 진술 후보를 고르고, 아니면 대답만 한다.
- 사회적 판단: 플레이어가 "자료"를 언급한 면담 뒤에만 자발적 자료 제공 후보를 고르고, 나머지는 보류한다.
- 마지막 대사: 판정 뒤 반응 판단에서 대답을 고른다(엔딩 반응기가 연결된 제품에서만 호출된다).

실제 모델의 응답 품질이나 협력 확률을 재는 실행이 아니다. 화면이 실제 런타임의 응답을 받아
그리는지 확인하기 위한 것이다. `scripts/check-play-flow-b.mjs`가 이 서버를 띄워 브라우저로 플레이한다.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "game/server")]

import uvicorn  # noqa: E402
from pydantic_ai.messages import ModelResponse, ToolCallPart, UserPromptPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

from agent.app.play import product_app  # noqa: E402

# 주민별 공식 진술 후보를 고르는 기준 문구(CASE 01 statementCandidates의 canonicalText 일부).
STATEMENT_KEYS = ("밀쳤고", "허위 자백", "직접 들")
CALLS = {"interview": 0, "statement": 0, "social": 0, "offer": 0, "ending": 0}


def prompt_of(messages):
    return json.loads(
        next(
            part.content
            for message in messages
            for part in message.parts
            if isinstance(part, UserPromptPart)
        )
    )


async def fixed_model(messages, info):
    prompt = prompt_of(messages)
    if not any(entry.active for entry in info.model_request_parameters.deferred_capabilities):
        skill = "social-decision" if prompt["task"] == "npc_event_action" else "interview-judgment"
        return ModelResponse(parts=[ToolCallPart("load_capability", {"id": skill})])
    if prompt["task"] == "npc_event_action":
        CALLS["social"] += 1
        asked = "자료" in ((prompt.get("player_action") or {}).get("text") or "")
        selection = next(
            (
                row["number"]
                for row in prompt["candidates"]
                if asked and row.get("candidate", {}).get("type") == "offer_evidence"
            ),
            None,
        )
        CALLS["offer"] += selection is not None
        args = {"candidate": selection, "grounds": []}
        return ModelResponse(parts=[ToolCallPart("submit_judgment", args)])
    if prompt["task"] == "final_reaction_after_verdict":
        # 판정 뒤 마지막 대사(#39): 대답만 고른다. 대사 문구는 A 런타임의 기존 렌더러가 정한다.
        CALLS["ending"] += 1
        args = {"purpose": "answer", "grounds": []}
        return ModelResponse(parts=[ToolCallPart("submit_judgment", args)])
    CALLS["interview"] += 1
    text = prompt["player_action"].get("text") or ""
    args = {"purpose": "answer", "grounds": []}
    if "사실대로" in text:
        number = next(
            (
                row["number"]
                for row in prompt.get("statement_candidates", [])
                if not row["corrects"]
                and any(key in row["canonicalText"] for key in STATEMENT_KEYS)
            ),
            None,
        )
        if number is not None:
            CALLS["statement"] += 1
            args["statement_candidate"] = number
    return ModelResponse(parts=[ToolCallPart("submit_judgment", args)])


async def serve(args):
    args.npc_db.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    async with product_app(args.game_db, args.npc_db, FunctionModel(fixed_model)) as (app, *_):

        @app.get("/__verification/model-calls")
        def model_calls():
            return dict(CALLS)

        # 정적 화면 파일보다 먼저 찾도록 방금 추가한 경로를 맨 앞으로 옮긴다.
        app.router.routes.insert(0, app.router.routes.pop())
        config = uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level="warning")
        await uvicorn.Server(config).serve()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-db", type=Path, required=True)
    parser.add_argument("--npc-db", type=Path, required=True)
    parser.add_argument("--port", type=int, default=3100)
    asyncio.run(serve(parser.parse_args()))


if __name__ == "__main__":
    main()
