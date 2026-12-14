#!/bin/sh
# 호스팅 환경의 PORT를 따르고, GEMINI_API_KEY가 있으면 실제 모델을 사용한다.
set -eu
DATA="${DATA_DIR:-/tmp/muyeon}"
set -- --game-db "$DATA/game.sqlite" --npc-db "$DATA/private/npc.sqlite" \
  --host 0.0.0.0 --port "${PORT:-3000}" --session-requests "${SESSION_REQUESTS:-40}"
if [ -n "${GEMINI_API_KEY:-}" ]; then set -- "$@" --live-gemini; fi
exec agent/.venv/bin/python -m agent.app.play "$@"
