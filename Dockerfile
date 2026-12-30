FROM node:22-bookworm-slim AS web-build

WORKDIR /app
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/package.json
RUN npm ci
COPY apps/web ./apps/web
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS runtime

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra analytics

COPY scripts ./scripts
COPY apps/api ./apps/api
COPY --from=web-build /app/apps/web/dist ./apps/web/dist

RUN useradd --system --create-home app \
    && mkdir -p /tacticalgenome-local/demo \
    && chown -R app:app /app /tacticalgenome-local
USER app

RUN python -m scripts.demo --prepare-only

ENV TG_GENOME_PATH=/tacticalgenome-local/demo/genome.json \
    TG_WEB_DIST=/app/apps/web/dist

EXPOSE 8080
CMD ["python", "-m", "scripts.demo", "--host", "0.0.0.0", "--port", "8080"]