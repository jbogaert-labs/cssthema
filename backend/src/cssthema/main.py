"""FastAPI app factory."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from cssthema import __version__
from cssthema.api import ct_public, health, public, well_known
from cssthema.api import v1 as api_v1
from cssthema.api.errors import Problem, install_error_handlers
from cssthema.api.middleware import RequestContextMiddleware
from cssthema.config import MIN_SECRET_LENGTH, Settings, get_settings
from cssthema.db.session import create_engine, create_sessionmaker
from cssthema.locales.openapi_text import translate_spec
from cssthema.logging import configure_logging, get_logger
from cssthema.services import bundled_themes, crashlog, taal, url_import
from cssthema.services.css_delivery import REFRESH_TIMEOUT_S, CssDelivery

log = get_logger(__name__)


async def _chosen_language(
    sessionmaker: async_sessionmaker[AsyncSession], settings: Settings
) -> str | None:
    """DEFAULT_LANGUAGE, the language an admin chose in the dashboard, or else the dashboard's
    own default (English): an answer without Accept-Language follows the same language as the
    dashboard of someone who chose none."""
    if settings.default_language and not taal.valid(settings.default_language):
        log.warning("default_language_invalid", value=settings.default_language[:20])
    try:
        async with sessionmaker() as session:
            code, _source = await taal.default_language(session, settings)
    except Exception:  # the language may never stop the start
        return taal.FALLBACK
    return code


def create_app(
    settings: Settings | None = None,
    *,
    css_refresh_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    """Bouwt de app; `css_refresh_transport` vervangt in tests de nginx-refresh-calls."""
    settings = settings or get_settings()
    url_import.configure(settings.outbound_allow)
    configure_logging(
        settings.log_level,
        json=settings.log_json,
        crash_dir=None
        if settings.environment == "test"
        else crashlog.directory(settings.storage_dir),
        role="api",
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        problem = settings.serving_problem()
        if problem is not None:
            log.error("startup_refused", reason=problem)
            raise RuntimeError(problem)
        if settings.environment != "test" and (
            len(settings.secret_key.get_secret_value()) < MIN_SECRET_LENGTH
        ):
            log.warning("secret_key_short", minimum=MIN_SECRET_LENGTH)
        if settings.environment != "production":
            log.warning(
                "environment_not_production",
                environment=settings.environment,
                detail="set ENVIRONMENT=production for a real installation",
            )
        if settings.api_docs_enabled:
            log.warning("api_docs_enabled", detail="/api/docs and /api/redoc are reachable")
        if not settings.login_required:
            log.warning("login_disabled", detail="AUTH_MODE=geen: every request is the admin")
        engine = create_engine(settings)
        app.state.engine = engine
        app.state.sessionmaker = create_sessionmaker(engine)
        # A pool of its own for the public CSS and /readyz: they keep answering when the
        # dashboard or a burst of imports uses every connection of the other pool.
        public_engine = create_engine(settings, "public")
        app.state.public_engine = public_engine
        # Alleen een connect-timeout: een socket_timeout zou later ook blokkerende
        # reads (SSE voor job-events) afbreken. Health-probes hebben hun eigen timeout.
        app.state.redis = Redis.from_url(str(settings.redis_url), socket_connect_timeout=2)
        # Refresh-client voor de nginx-cache (spike S3); trust_env=False: nooit via een
        # HTTP(S)_PROXY uit de omgeving naar de interne refresh-server.
        refresh_http = httpx.AsyncClient(
            timeout=REFRESH_TIMEOUT_S, trust_env=False, transport=css_refresh_transport
        )
        app.state.css_delivery = CssDelivery(
            app.state.redis,
            refresh_http,
            settings.css_refresh_url,
            create_sessionmaker(public_engine),
        )
        app.state.background_tasks = set()  # bv. de host-controle (services/host_health.py)
        # API answers without Accept-Language follow the installation's chosen default language.
        app.state.request_language = await _chosen_language(app.state.sessionmaker, settings)
        if settings.bundled_themes and settings.environment != "test":
            task = asyncio.create_task(
                bundled_themes.sync_at_startup(
                    app.state.sessionmaker, app.state.redis, app.state.css_delivery, settings
                )
            )
            app.state.background_tasks.add(task)
            task.add_done_callback(app.state.background_tasks.discard)
        log.info("startup", version=__version__, environment=settings.environment)
        try:
            yield
        finally:
            for task in app.state.background_tasks:
                task.cancel()
            await app.state.css_delivery.aclose()
            await refresh_http.aclose()
            await app.state.redis.aclose()
            await engine.dispose()
            await public_engine.dispose()

    api_docs_off = not settings.api_docs_enabled
    app = FastAPI(
        title="cssthema API",
        version=__version__,
        description="LookForge (cssthema): one look for all your self-hosted apps. "
        "Docs: https://docs.jbogaert.be/lookforge/",
        # De docs-pagina's laden Swagger UI en ReDoc van een publiek CDN: standaard alleen buiten
        # productie (API_DOCS), zodat er nooit vreemde scripts op het dashboard-domein draaien.
        # Het schema staat in de repo (backend/openapi.json, `make openapi`).
        openapi_url=None if api_docs_off else "/api/v1/openapi.json",
        docs_url=None if api_docs_off else "/api/docs",
        redoc_url=None if api_docs_off else "/api/redoc",
        lifespan=lifespan,
        responses={500: {"model": Problem, "description": "Interne fout"}},
    )
    app.state.settings = settings
    app.add_middleware(RequestContextMiddleware)
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(well_known.router)
    app.include_router(api_v1.router)
    # Gedeelde themaset /ct/… (plugin themaset; 404 als hij uit staat).
    app.include_router(ct_public.router)
    # Als laatste: `/{slug}.css` mag geen andere route overschaduwen.
    app.include_router(public.router)
    _english_openapi(app)
    return app


def _english_openapi(app: FastAPI) -> None:
    """Het OpenAPI-document met Engelse beschrijvingen (de code beschrijft in het Nederlands)."""
    build = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            translate_spec(build())
        return app.openapi_schema or build()

    app.openapi = openapi  # type: ignore[method-assign]


app = create_app()
