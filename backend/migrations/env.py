"""Alembic-omgeving (async). Migraties draaien onder een PostgreSQL advisory lock,
zodat meerdere api-replica's die tegelijk starten niet tegelijk migreren (zie db/migrating.py)."""

import asyncio

from alembic import context
from sqlalchemy import URL, Connection
from sqlalchemy.ext.asyncio import create_async_engine

from cssthema.config import get_settings
from cssthema.db import models  # noqa: F401  (registreert alle tabellen)
from cssthema.db.base import Base
from cssthema.db.migrating import migration_lock, newer_revision, with_lock_timeout
from cssthema.db.roles import grant_app_role
from cssthema.db.session import connection_url
from cssthema.logging import get_logger

log = get_logger("cssthema.migrations")

target_metadata = Base.metadata


def _url() -> URL:
    settings = get_settings()
    dsn = settings.migration_database_url or settings.database_url
    if dsn is None:  # filled in by Settings itself
        raise RuntimeError("DATABASE_URL is not set")
    return connection_url(dsn)


def _migrate(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        transaction_per_migration=True,
    )
    migration = context.get_context()
    # Alleen bij `upgrade` (zo start de api) is een nieuwere database geen fout.
    command = getattr(migration.opts.get("fn"), "__name__", "")
    if command == "upgrade":
        known = [script.revision for script in context.script.walk_revisions()]
        newer = newer_revision(migration.get_current_heads(), known)
        if newer is not None:
            log.warning(
                "database_newer_than_code",
                database=newer,
                code=context.script.get_current_head(),
                detail="another node runs a newer release; no migration was run",
            )
            return
    with context.begin_transaction():
        context.run_migrations()


def _run(connection: Connection) -> None:
    with migration_lock(connection):
        with_lock_timeout(connection, lambda: _migrate(connection))
        # Aparte app-rol (MIGRATION_DATABASE_URL): na elke migratie de rechten bijwerken.
        settings = get_settings()
        if settings.migration_database_url is not None and settings.database_url is not None:
            app_role = settings.database_url.hosts()[0].get("username")
            if app_role:
                grant_app_role(connection, app_role)
                connection.commit()


async def run_migrations_online() -> None:
    engine = create_async_engine(_url())
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_run)
            await connection.commit()
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=_url(),
        target_metadata=target_metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(run_migrations_online())
