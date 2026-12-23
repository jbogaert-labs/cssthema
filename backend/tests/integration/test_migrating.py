"""Migreren terwijl andere api's of requests bezig zijn, op een eigen, tijdelijke database."""

import uuid
from collections.abc import Callable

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
from tests.integration.database import alembic

SECRET = "JBSWY3DPEHPK3PXP"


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


async def _insert_theme(engine: AsyncEngine, css: str) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "WITH theme AS (INSERT INTO themes (id, slug, name, status, draft_css, "
                "latest_version_number, lock_version, tags) VALUES (gen_random_uuid(), "
                "'it-hash', 'Hash', 'draft', :css, 1, 1, '{}') RETURNING id) "
                "INSERT INTO theme_versions (id, theme_id, version_number, css_source, "
                "css_compiled, sha256, size_bytes, source, lint_warnings) "
                "SELECT gen_random_uuid(), id, 1, :css, :css, '\\x00', 1, 'manual', '[]' FROM theme"
            ),
            {"css": css},
        )


async def test_css_hashes_are_added_without_rewriting_the_tables(database: URL) -> None:
    """A rewrite keeps every request on a theme waiting, with many versions for a long time."""
    assert alembic(database, "upgrade", "0013").returncode == 0
    engine = create_async_engine(database)
    files = text(
        "SELECT relname, relfilenode FROM pg_class WHERE relname IN ('themes', 'theme_versions')"
    )
    hashes = text(
        "SELECT t.draft_md5 = md5(t.draft_css), v.source_md5 = md5(v.css_source) "
        "FROM themes t JOIN theme_versions v ON v.theme_id = t.id"
    )
    try:
        await _insert_theme(engine, "a{color:red}")
        async with engine.connect() as conn:
            before = set(await conn.execute(files))
        await engine.dispose()
        done = alembic(database, "upgrade", "head")
        assert done.returncode == 0, done.stderr
        async with engine.begin() as conn:
            assert set(await conn.execute(files)) == before
            assert (await conn.execute(hashes)).one() == (True, True)
            # From now on the database keeps them, also for an api that does not know them.
            await conn.execute(text("UPDATE themes SET draft_css = 'a{color:blue}'"))
            assert (await conn.execute(hashes)).one() == (True, True)
            await conn.execute(text("DELETE FROM themes"))
        await _insert_theme(engine, "a{color:tan}")
        async with engine.connect() as conn:
            assert (await conn.execute(hashes)).one() == (True, True)
            # Versions are still immutable.
            with pytest.raises(DBAPIError, match="immutable"):
                await conn.execute(text("UPDATE theme_versions SET message = 'x'"))
        await engine.dispose()
        done = alembic(database, "downgrade", "0013")
        assert done.returncode == 0, done.stderr
    finally:
        await engine.dispose()


async def test_generated_hash_columns_stay(database: URL) -> None:
    """A development database can have the first form of 0014, with generated columns."""
    assert alembic(database, "upgrade", "0013").returncode == 0
    engine = create_async_engine(database)
    try:
        await _insert_theme(engine, "a{color:red}")
        async with engine.begin() as conn:
            for table, column, source in (
                ("themes", "draft_md5", "draft_css"),
                ("theme_versions", "source_md5", "css_source"),
            ):
                await conn.execute(
                    text(
                        f"ALTER TABLE {table} ADD COLUMN {column} varchar(32) "
                        f"GENERATED ALWAYS AS (md5({source})) STORED"
                    )
                )
            await conn.execute(text("UPDATE alembic_version SET version_num = '0014'"))
        await engine.dispose()
        for command, revision in (("upgrade", "head"), ("downgrade", "0013")):
            done = alembic(database, command, revision)
            assert done.returncode == 0, done.stderr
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


async def test_a_deadlock_is_tried_again(database: URL) -> None:
    engine = create_async_engine(database)
    calls: list[int] = []

    def migrate(connection: Connection) -> None:
        def once() -> None:
            calls.append(1)
            if len(calls) == 1:
                connection.execute(
                    text("DO $$ BEGIN RAISE EXCEPTION 'x' USING ERRCODE = '40P01'; END $$")
                )

        migrating.with_lock_timeout(connection, once, pause=0)

    try:
        await _sync(engine, migrate)
        assert len(calls) == 2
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
