#!/bin/sh
# 호스팅 환경의 PORT를 따르고, GEMINI_API_KEY가 있으면 실제 모델을 사용한다.
# 평가·시연 배포(#182)는 공통 비밀번호(ACCESS_PASSWORD)와 서버 전체 모델 호출 상한
# (SERVER_REQUESTS)이 모두 있어야 시작한다. 로컬 실행(python -m agent.app.play)은 영향이 없다.
set -eu
: "${ACCESS_PASSWORD:?ACCESS_PASSWORD(공통 비밀번호)를 설정해야 합니다}"
: "${SERVER_REQUESTS:?SERVER_REQUESTS(서버 전체 모델 호출 상한)를 설정해야 합니다}"
DATA="${DATA_DIR:-/tmp/muyeon}"
set -- --game-db "$DATA/game.sqlite" --npc-db "$DATA/private/npc.sqlite" \
  --host 0.0.0.0 --port "${PORT:-3000}" --session-requests "${SESSION_REQUESTS:-40}" \
  --server-requests "$SERVER_REQUESTS" --require-access-password
if [ -n "${GEMINI_API_KEY:-}" ]; then set -- "$@" --live-gemini; fi
exec agent/.venv/bin/python -m agent.app.play "$@"
