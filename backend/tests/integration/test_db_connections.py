"""Databaseverbindingen: tijdslimieten, een alleen-lezen node en traag werk zonder verbinding."""

import asyncio
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine

from cssthema.api import health
from cssthema.config import Settings
from cssthema.db.session import create_engine
from cssthema.services import oidc_login, url_import
from tests.integration.api_helpers import Api


async def test_connections_have_time_limits(engine: AsyncEngine) -> None:
    async with engine.connect() as conn:
        shown = [
            await conn.scalar(text(f"SHOW {name}"))
            for name in (
                "statement_timeout",
                "lock_timeout",
                "idle_in_transaction_session_timeout",
            )
        ]
    assert shown == ["1min", "30s", "2min"]


async def test_limits_survive_a_rollback_and_can_be_switched_off(settings: Settings) -> None:
    engine = create_engine(settings.model_copy(update={"database_statement_timeout": 0}))
    try:
        for _ in range(2):  # the second time on a connection that went back to the pool
            async with engine.connect() as conn:
                assert await conn.scalar(text("SHOW statement_timeout")) == "0"
                assert await conn.scalar(text("SHOW lock_timeout")) == "30s"
                await conn.rollback()
    finally:
        await engine.dispose()


async def test_write_on_a_read_only_server_renews_the_pool(settings: Settings) -> None:
    engine = create_engine(settings)
    try:
        async with engine.connect() as conn:
            before = await conn.scalar(text("SELECT pg_backend_pid()"))
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT pg_backend_pid()")) == before
            await conn.rollback()
            await conn.execute(text("SET TRANSACTION READ ONLY"))
            with pytest.raises(DBAPIError) as caught:
                await conn.execute(text("CREATE TABLE it_read_only (id int)"))
            assert caught.value.connection_invalidated
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT pg_backend_pid()")) != before
    finally:
        await engine.dispose()


async def test_readyz_refuses_a_read_only_database(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health, "DATABASE_QUERY", "SELECT 'UTF8', true")
    response = await api.client.get("/readyz")
    assert response.status_code == 503
    checks = response.json()["checks"]
    assert checks["database"] == "ok" and checks["database_writable"] == "error"
    monkeypatch.undo()
    assert (await api.client.get("/readyz")).status_code == 200


async def test_url_import_holds_no_connection_while_fetching(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    in_use: list[int] = []
    running = most = 0

    async def slow(url: str, **_: Any) -> None:
        nonlocal running, most
        running += 1
        most = max(most, running)
        await asyncio.sleep(0.1)
        in_use.append(api.app.state.engine.pool.checkedout())
        running -= 1
        raise TimeoutError

    async def allowed(url: str) -> None:
        return None

    monkeypatch.setattr(url_import, "fetch", slow)
    monkeypatch.setattr(url_import, "check_url", allowed)
    answers = await asyncio.gather(
        *(
            api.client.post("/api/v1/pages/url", json={"url": f"https://a{i}.example.com/"})
            for i in range(12)
        )
    )
    assert {answer.status_code for answer in answers} == {422}
    assert len(in_use) == 12 and max(in_use) <= 1
    assert most == url_import.MAX_PARALLEL_IMPORTS


async def test_public_css_works_while_the_dashboard_pool_is_full(api: Api) -> None:
    pool = api.app.state.engine.pool
    size = pool.size() + 10
    held = [await api.app.state.engine.connect() for _ in range(size)]
    try:
        async with asyncio.timeout(5):
            assert (await api.client.get("/it-bestaat-niet.css")).status_code == 404
            assert (await api.client.get("/readyz")).status_code == 200
    finally:
        for conn in held:
            await conn.close()


async def test_system_info_holds_no_connection_during_the_sso_probe(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    in_use: list[int] = []

    async def probe(*_: Any) -> oidc_login.Probe:
        in_use.append(api.app.state.engine.pool.checkedout())
        return oidc_login.Probe(reachable=True, ms=1, error=None)

    monkeypatch.setattr(oidc_login, "probe", probe)
    api.app.state.settings = api.app.state.settings.model_copy(
        update={
            "auth_mode": "geen",
            "oidc_issuer": "https://auth.example.com/",
        }
    )
    monkeypatch.setattr(Settings, "sso_enabled", property(lambda _: True))
    response = await api.client.get("/api/v1/system")
    assert response.status_code == 200, response.text
    assert in_use == [0]
