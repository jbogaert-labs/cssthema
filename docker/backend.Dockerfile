# syntax=docker/dockerfile:1.7
# Eén backend-codebase, twee targets: `api` (slank) en `worker`.
# Vanaf fase 2 krijgt `worker` Playwright/Chromium (zie docs/02 § 1.1).

FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app

# uv is only needed to build the virtualenv; it does not end up in the api or worker image.
FROM base AS deps
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
RUN pip install --no-cache-dir "uv>=0.13.4,<0.14"
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

FROM deps AS build
COPY backend/ ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

FROM base AS app
# /data/storage bestaat al in de image met de juiste eigenaar, zodat een nieuw
# named volume op dat pad die eigenaar overneemt (anders root:root).
RUN useradd --system --uid 10001 --home /app cssthema \
    && mkdir -p /data/storage \
    && chown cssthema /app /data/storage
COPY --from=build --chown=cssthema /app /app
# De thema's uit de repo, voor "Huisstijl op alle hosts" (zie Settings.themes_dir).
COPY --chown=cssthema themes/ /app/themes/
ENV THEMES_DIR=/app/themes
USER cssthema

# Versie-info voor Beheer > Over & updates: `docker build --build-arg BUILD_COMMIT=$(git rev-parse
# HEAD) --build-arg BUILD_DATE=$(date -u +%FT%TZ)`; leeg = onbekend (geen .git in de image).
ARG BUILD_COMMIT=""
ARG BUILD_DATE=""
ENV BUILD_COMMIT=${BUILD_COMMIT} \
    BUILD_DATE=${BUILD_DATE}

FROM app AS api
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz').status==200 else 1)"
ENTRYPOINT ["/app/docker-entrypoint.sh"]
# nginx stuurt alleen het door real_ip bepaalde client-IP als X-Forwarded-For door, en
# de api is alleen via nginx bereikbaar. Access-logs komen uit RequestContextMiddleware.
CMD ["uvicorn", "cssthema.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log"]

FROM app AS worker
CMD ["arq", "cssthema.worker.WorkerSettings"]
