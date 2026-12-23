"""Migreren terwijl andere api's of requests bezig zijn, op een eigen, tijdelijke database."""

import os
import subprocess
import sys
import uuid
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from cssthema.config import Settings
from cssthema.db import migrating, roles
from cssthema.db.models import User
from cssthema.db.models._secret import PREFIX, encrypt_plain_secrets
from cssthema.db.session import connection_url

BACKEND = Path(__file__).parents[2]
SECRET = "JBSWY3DPEHPK3PXP"


@pytest.fixture
async def database(engine: AsyncEngine, settings: Settings) -> AsyncIterator[URL]:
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


def alembic(url: URL, *args: str) -> "subprocess.CompletedProcess[str]":
    dsn = url.set(drivername="postgresql+asyncpg").render_as_string(hide_password=False)
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND,
        env={**os.environ, "DATABASE_URL": dsn},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


async def test_secrets_stay_readable_for_the_previous_release(database: URL) -> None:
    done = alembic(database, "upgrade", "0010")
    assert done.returncode == 0, done.stderr
    engine = create_async_engine(database)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    stored = text("SELECT totp_secret FROM users WHERE email = 'mfa@example.com'")
    try:
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO users (id, oidc_subject, email, display_name, role, "
                    "role_override, is_active, totp_secret) "
                    "VALUES (gen_random_uuid(), 'it-mfa', 'mfa@example.com', 'Mfa', "
                    "'viewer', false, true, :secret)"
                ),
                {"secret": SECRET},
            )
        await engine.dispose()
        done = alembic(database, "upgrade", "head")
        assert done.returncode == 0, done.stderr
        async with maker() as session:
            assert await session.scalar(stored) == SECRET
            assert await encrypt_plain_secrets(session) == 1
            assert await encrypt_plain_secrets(session) == 0
            assert str(await session.scalar(stored)).startswith(PREFIX)
            user_id = await session.scalar(
                text("SELECT id FROM users WHERE email = 'mfa@example.com'")
            )
            user = await session.get(User, user_id)
            assert user is not None and user.totp_secret == SECRET
        await engine.dispose()  # new connections: the column type changes under them
        # Going back gives the previous release its plain secret again.
        done = alembic(database, "downgrade", "0010")
        assert done.returncode == 0, done.stderr
        await engine.dispose()
        async with maker() as session:
            assert await session.scalar(stored) == SECRET
    finally:
        await engine.dispose()


async def test_an_older_api_starts_on_a_newer_database(database: URL) -> None:
    assert alembic(database, "upgrade", "head").returncode == 0
    engine = create_async_engine(database)

    async def pretend(revision: str) -> None:
        async with engine.begin() as conn:
            await conn.execute(text("UPDATE alembic_version SET version_num = :r"), {"r": revision})

    try:
        await pretend("9999")
        done = alembic(database, "upgrade", "head")
        assert done.returncode == 0, done.stderr
        assert "database_newer_than_code" in done.stdout + done.stderr
        # Anything else unknown stays an error.
        await pretend("abcdef")
        assert alembic(database, "upgrade", "head").returncode != 0
    finally:
        await engine.dispose()


def test_newer_revision() -> None:
    known = ["0001", "0013"]
    assert migrating.newer_revision(["0014"], known) == "0014"
    for stored in (["0013"], [], ["0012"], ["abcd"], ["99999"]):
        assert migrating.newer_revision(stored, known) is None


def test_sql_output_works_up_and_explains_down(settings: Settings) -> None:
    assert settings.database_url is not None
    url = connection_url(settings.database_url)
    done = alembic(url, "upgrade", "head", "--sql")
    assert done.returncode == 0, done.stderr
    assert "VARCHAR(255)" in done.stdout
    done = alembic(url, "downgrade", "0011:0010", "--sql")
    assert done.returncode != 0
    assert "alembic downgrade 0010" in done.stderr


async def _sync(engine: AsyncEngine, call: Callable[[Connection], None]) -> None:
    async with engine.connect() as conn:
        await conn.run_sync(call)


async def test_a_busy_table_is_tried_again(database: URL, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(migrating, "LOCK_TIMEOUT_MS", 100)
    engine = create_async_engine(database)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("CREATE TABLE druk (id int)"))
        async with engine.connect() as reader:
            await reader.execute(text("SELECT * FROM druk"))  # an open transaction holds a lock
            calls: list[int] = []

            def migrate(connection: Connection, attempts: int) -> None:
                def alter() -> None:
                    calls.append(1)
                    connection.execute(text("ALTER TABLE druk ADD COLUMN naam text"))
                    connection.commit()

                migrating.with_lock_timeout(connection, alter, attempts=attempts, pause=0)

            with pytest.raises(DBAPIError):
                await _sync(engine, lambda conn: migrate(conn, 3))
            assert len(calls) == 3
            await reader.rollback()
            await _sync(engine, lambda conn: migrate(conn, 1))
    finally:
        await engine.dispose()


async def test_one_api_migrates_at_a_time_and_errors_stay_visible(database: URL) -> None:
    engine = create_async_engine(database)

    def fail(connection: Connection) -> None:
        with migrating.migration_lock(connection):
            connection.execute(text("SELECT 1 FROM bestaat_niet"))

    def wait(connection: Connection) -> None:
        with migrating.migration_lock(connection, wait=0.1, pause=0.05):
            pass

    try:
        with pytest.raises(DBAPIError, match="bestaat_niet"):
            await _sync(engine, fail)
        await _sync(engine, wait)  # the lock is free again
        async with engine.connect() as other:
            key = {"id": migrating.MIGRATION_LOCK_ID}
            await other.execute(text("SELECT pg_advisory_lock(:id)"), key)
            with pytest.raises(TimeoutError, match="another api"):
                await _sync(engine, wait)
            await other.execute(text("SELECT pg_advisory_unlock(:id)"), key)
    finally:
        await engine.dispose()


async def test_app_role_rights_are_only_written_when_missing(database: URL) -> None:
    assert alembic(database, "upgrade", "head").returncode == 0
    engine = create_async_engine(database)
    role = f"it_app_{uuid.uuid4().hex[:8]}"
    results: list[bool] = []

    def grant(connection: Connection) -> None:
        results.append(roles.grant_app_role(connection, role))
        connection.commit()

    async def run(statement: str) -> None:
        async with engine.begin() as conn:
            await conn.execute(text(statement))

    try:
        await run(f"CREATE ROLE {role}")
        await _sync(engine, grant)
        await _sync(engine, grant)
        await run("CREATE TABLE nieuw (id serial)")
        await _sync(engine, grant)
        await _sync(engine, grant)
        await run(f"GRANT UPDATE ON audit_logs TO {role}")
        await _sync(engine, grant)
        await _sync(engine, grant)
        assert results == [True, False, True, False, True, False]
    finally:
        await run(f"DROP OWNED BY {role}")
        await run(f"DROP ROLE {role}")
        await engine.dispose()
