# 시연용 제품 서버(agent + game) 단일 컨테이너 이미지
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
# 콜드 스타트 단축(#182): 바이트코드를 이미지에 미리 만들어 둔다. 임시 디스크라 기동할 때마다
# 다시 컴파일하던 시간이 빠진다(0.1 CPU 로컬 재현에서 /healthz 응답까지 약 34초 → 16초).
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /srv
COPY agent/pyproject.toml agent/uv.lock agent/
COPY game/server/pyproject.toml game/server/uv.lock game/server/
RUN uv sync --project agent --locked --no-dev \
 && uv sync --project game/server --locked --no-dev

COPY agent agent
COPY game game
COPY shared shared
RUN python -m compileall -q agent/app agent/runtime_validation game/server/app
COPY deploy/start.sh deploy/start.sh

ENV PYTHONPATH=/srv/game/server:/srv/game/server/.venv/lib/python3.12/site-packages
EXPOSE 3000
CMD ["sh", "deploy/start.sh"]
