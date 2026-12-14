# 시연용 제품 서버(agent + game) 단일 컨테이너 이미지
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1

WORKDIR /srv
COPY agent/pyproject.toml agent/uv.lock agent/
COPY game/server/pyproject.toml game/server/uv.lock game/server/
RUN uv sync --project agent --locked --no-dev \
 && uv sync --project game/server --locked --no-dev

COPY agent agent
COPY game game
COPY shared shared
COPY deploy/start.sh deploy/start.sh

ENV PYTHONPATH=/srv/game/server:/srv/game/server/.venv/lib/python3.12/site-packages
EXPOSE 3000
CMD ["sh", "deploy/start.sh"]
