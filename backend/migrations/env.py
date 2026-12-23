"""Alembic-omgeving (async). Migraties draaien onder een PostgreSQL advisory lock,
zodat meerdere api-replica's die tegelijk starten niet tegelijk migreren."""

import asyncio

from alembic import context
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import create_async_engine

from cssthema.config import get_settings
from cssthema.db import models  # noqa: F401  (registreert alle tabellen)
from cssthema.db.base import Base
from cssthema.db.roles import grant_app_role

MIGRATION_LOCK_ID = 727_001  # willekeurig maar vast

target_metadata = Base.metadata


def _run(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        transaction_per_migration=True,
    )
    connection.execute(text("SELECT pg_advisory_lock(:id)"), {"id": MIGRATION_LOCK_ID})
    try:
        with context.begin_transaction():
            context.run_migrations()
        # Aparte app-rol (MIGRATION_DATABASE_URL): na elke migratie de rechten bijwerken.
        settings = get_settings()
        if settings.migration_database_url is not None and settings.database_url is not None:
            app_role = settings.database_url.hosts()[0].get("username")
            if app_role:
                grant_app_role(connection, app_role)
                connection.commit()
    finally:
        connection.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": MIGRATION_LOCK_ID})


async def run_migrations_online() -> None:
    settings = get_settings()
    engine = create_async_engine(str(settings.migration_database_url or settings.database_url))
    async with engine.connect() as connection:
        await connection.run_sync(_run)
        await connection.commit()
    await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=str(get_settings().migration_database_url or get_settings().database_url),
        target_metadata=target_metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(run_migrations_online())
