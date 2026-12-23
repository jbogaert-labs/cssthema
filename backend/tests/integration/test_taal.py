"""Taal van het dashboard: eigen keuze per account en de standaardtaal van de installatie."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from cssthema import __version__
from cssthema.config import Settings
from cssthema.db.models import Setting
from cssthema.db.models.enums import UserRole
from cssthema.main import create_app
from cssthema.services import accounts, taal
from tests.integration.test_oidc import _local_login, _ready_local


async def _clear(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(delete(Setting).where(Setting.key == taal.KEY))


@pytest.fixture
async def client(settings: Settings, engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    await _clear(engine)
    app = create_app(settings.model_copy(update={"auth_mode": "lokaal"}))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c,
    ):
        yield c
    await _clear(engine)


async def test_default_and_own_language(client: AsyncClient, engine: AsyncEngine) -> None:
    assert (await client.get("/api/v1/meta")).json()["default_language"] == "en"
    email, secret = await _ready_local(engine, mfa=True)
    await _local_login(client, engine, email, secret)
    assert (await client.get("/api/v1/auth/me")).json()["user"]["language"] is None

    bad = await client.put("/api/v1/account/taal", json={"language": "nederlands!"})
    assert bad.status_code == 422
    mine = await client.put("/api/v1/account/taal", json={"language": "nl"})
    assert mine.status_code == 200, mine.text
    assert (await client.get("/api/v1/auth/me")).json()["user"]["language"] == "nl"
    back = await client.put("/api/v1/account/taal", json={"language": None})
    assert back.json()["language"] is None

    start = (await client.get("/api/v1/settings/taal")).json()
    assert start == {"language": "en", "source": "standaard"}
    saved = await client.put("/api/v1/settings/taal", json={"language": "nl"})
    assert saved.json() == {"language": "nl", "source": "dashboard"}
    assert (await client.get("/api/v1/meta")).json()["default_language"] == "nl"


async def test_environment_wins(settings: Settings, engine: AsyncEngine) -> None:
    await _clear(engine)
    app = create_app(settings.model_copy(update={"auth_mode": "lokaal", "default_language": "nl"}))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c,
    ):
        anonymous = (await c.get("/api/v1/meta")).json()
        assert anonymous["default_language"] == "nl"
        assert anonymous["version"] is None  # geen versie zonder aanmelden
        email, secret = await _ready_local(engine, mfa=True)
        await _local_login(c, engine, email, secret)
        assert (await c.get("/api/v1/meta")).json()["version"] == __version__
        assert (await c.get("/api/v1/settings/taal")).json()["source"] == "omgeving"
        refused = await c.put("/api/v1/settings/taal", json={"language": "en"})
        assert refused.status_code == 409


async def test_invalid_environment_language_does_not_block(
    settings: Settings, engine: AsyncEngine
) -> None:
    await _clear(engine)
    assert Settings(default_language=" NL ").default_language == "nl"
    app = create_app(
        settings.model_copy(update={"auth_mode": "lokaal", "default_language": "nederlands!"})
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c,
    ):
        email, secret = await _ready_local(engine, mfa=True)
        await _local_login(c, engine, email, secret)
        saved = await c.put("/api/v1/settings/taal", json={"language": "nl"})
        assert saved.status_code == 200, saved.text
    await _clear(engine)


async def test_answers_without_accept_language_follow_the_chosen_default(
    settings: Settings, engine: AsyncEngine
) -> None:
    await _clear(engine)
    app = create_app(settings.model_copy(update={"auth_mode": "lokaal", "default_language": "en"}))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c,
    ):
        email, secret = await _ready_local(engine, mfa=True)
        await _local_login(c, engine, email, secret)
        missing = await c.get("/api/v1/themes/00000000-0000-7000-8000-000000000000")
        assert missing.status_code == 404
        assert missing.json()["title"] == "Theme not found"
        dutch = await c.get(
            "/api/v1/themes/00000000-0000-7000-8000-000000000000",
            headers={"Accept-Language": "nl"},
        )
        assert dutch.json()["title"] == "Thema niet gevonden"


async def test_viewer_may_change_own_language_only(
    client: AsyncClient, engine: AsyncEngine
) -> None:
    """A Viewer cannot change shared data, but their own dashboard language is theirs."""
    email, secret = await _ready_local(engine, mfa=True)
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user = await accounts.find_local(session, email)
        assert user is not None
        user.role = UserRole.VIEWER
        await session.commit()
    await _local_login(client, engine, email, secret)

    mine = await client.put("/api/v1/account/taal", json={"language": "nl"})
    assert mine.status_code == 200, mine.text
    assert (await client.get("/api/v1/auth/me")).json()["user"]["language"] == "nl"
    shared = await client.put("/api/v1/settings/taal", json={"language": "nl"})
    assert shared.status_code == 403
    theme = await client.post("/api/v1/themes", json={"name": "x", "slug": "x"})
    assert theme.status_code == 403


async def test_without_a_chosen_language_the_api_answers_in_english(client: AsyncClient) -> None:
    """Like the dashboard of someone who chose nothing: English, not the Dutch source texts."""
    missing = await client.get("/api/v1/themes/00000000-0000-0000-0000-000000000000")
    assert missing.headers["Content-Language"] == "en"
    dutch = await client.get(
        "/api/v1/themes/00000000-0000-0000-0000-000000000000", headers={"Accept-Language": "nl-BE"}
    )
    assert dutch.headers["Content-Language"] == "nl"
