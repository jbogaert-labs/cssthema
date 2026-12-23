import os
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from cssthema.config import Settings
from cssthema.db.session import connection_url, create_engine
from cssthema.main import create_app
from cssthema.services import host_health
from tests.integration.api_helpers import Api

if not os.environ.get("DATABASE_URL"):
    pytest.skip("DATABASE_URL niet gezet (integratietests)", allow_module_level=True)

_HERE = Path(__file__).parent


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    # `pytestmark` werkt niet in een conftest; markeer alles onder deze map expliciet.
    for item in items:
        if item.path.is_relative_to(_HERE):
            item.add_marker(pytest.mark.integration)


@pytest.fixture(scope="session")
async def engine(settings: Settings) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(settings)
    yield engine
    await engine.dispose()


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Sessie binnen een transactie die na de test wordt teruggedraaid.

    Verwacht een database waarop `alembic upgrade head` al gedraaid heeft.
    """
    async with engine.connect() as conn:
        trans = await conn.begin()
        maker = async_sessionmaker(
            bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        async with maker() as s:
            yield s
        await trans.rollback()


@pytest.fixture
async def database(engine: AsyncEngine, settings: Settings) -> AsyncIterator[URL]:
    """Een lege, tijdelijke database, voor tests die het schema zelf wijzigen."""
    name = f"it_migrate_{uuid.uuid4().hex[:8]}"
    admin = engine.execution_options(isolation_level="AUTOCOMMIT")
    async with admin.connect() as conn:
        await conn.execute(text(f"CREATE DATABASE {name}"))
    assert settings.database_url is not None
    try:
        yield connection_url(settings.database_url).set(database=name)
    finally:
        async with admin.connect() as conn:
            await conn.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))


# --- API-tests ------------------------------------------------------------------------------

HOST_HEALTH_KEYS = (
    host_health.SEEN_KEY,
    host_health.CHECK_KEY,
    host_health.CHECK_META_KEY,
    host_health.CHECK_LOCK_KEY,
    host_health.DRIFT_BASELINE_KEY,
    host_health.DRIFT_LAST_KEY,
    host_health.DRIFT_HISTORY_KEY,
)


@pytest.fixture
async def api(settings: Settings, engine: AsyncEngine, tmp_path: Path) -> AsyncIterator[Api]:
    css_dir = tmp_path / "css-files"
    css_dir.mkdir()
    state = Api(client=None, app=None, css_dir=css_dir)  # type: ignore[arg-type]

    def refresh(request: httpx.Request) -> httpx.Response:
        state.refresh_calls.append(request.url.path)
        if state.refresh_statuses:
            return httpx.Response(state.refresh_statuses.pop(0))
        return httpx.Response(state.refresh_status)

    app = create_app(
        settings.model_copy(
            update={
                "css_files_dir": css_dir,
                "storage_dir": tmp_path / "storage",
                "public_base_url": "https://css.example.be",
            }
        ),
        css_refresh_transport=httpx.MockTransport(refresh),
    )
    try:
        async with (
            app.router.lifespan_context(app),
            # The tests read the Dutch source texts; without the header the api answers in the
            # installation's default language (English unless one is chosen).
            AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
                headers={"Accept-Language": "nl"},
            ) as client,
        ):
            state.client = client
            state.app = app
            try:
                yield state
            finally:
                await app.state.redis.delete(*HOST_HEALTH_KEYS)
    finally:
        await cleanup_test_themes(engine)


async def cleanup_test_themes(engine: AsyncEngine) -> None:
    # Versies en redirects verdwijnen mee (ON DELETE CASCADE); audit-rijen blijven
    # (append-only) en verwijzen niet naar thema's.
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM themes WHERE slug LIKE 'it-%'"))
        await conn.execute(
            text("DELETE FROM host_bindings WHERE hostname LIKE 'it-%' OR hostname = '*'")
        )
        await conn.execute(text("DELETE FROM services WHERE base_url LIKE 'https://it-%'"))


# Ook de begrensde lijst van namen zonder eigen koppeling (host_health.record_seen).
HOST_HEALTH_KEYS = (*HOST_HEALTH_KEYS, host_health.SEEN_UNKNOWN_KEY)

# En de oude hash van vóór de sorted sets (host_health.migrate_legacy_seen).
HOST_HEALTH_KEYS = (*HOST_HEALTH_KEYS, host_health.LEGACY_SEEN_KEY)
