"""Audit-log retentie: oude rijen weg (ondanks de append-only-trigger), recente blijven."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from cssthema.db.models import AuditLog
from cssthema.db.roles import grant_app_role
from cssthema.services import audit
from cssthema.services.context import utcnow


async def test_prune_removes_only_old_rows_and_logs_itself(engine: AsyncEngine) -> None:
    maker = async_sessionmaker(engine, expire_on_commit=False)
    nieuw = f"it.nieuw-{uuid.uuid4().hex[:8]}"
    async with maker() as session:
        old = AuditLog(action="it.oud", entity_type="it", at=utcnow() - timedelta(days=800))
        new = AuditLog(action=nieuw, entity_type="it")
        session.add_all([old, new])
        await session.commit()

        assert await audit.prune(session, 0) == 0
        removed = await audit.prune(session, 730)
        assert removed >= 1
        actions = set(
            (
                await session.scalars(
                    select(AuditLog.action).where(AuditLog.entity_type.in_(["it", "audit"]))
                )
            ).all()
        )
        assert "it.oud" not in actions
        assert {nieuw, "audit.prune"} <= actions

        # Buiten prune blijft de tabel append-only.
        with pytest.raises(DBAPIError, match="not allowed"):
            await session.execute(text("DELETE FROM audit_logs WHERE action = :a"), {"a": nieuw})
        await session.rollback()
        count = await session.scalar(select(func.count()).where(AuditLog.action == nieuw))
        assert count == 1


async def test_separate_app_role_cannot_change_the_audit_log(engine: AsyncEngine) -> None:
    """With MIGRATION_DATABASE_URL the app role may add and read audit rows, prune old ones
    through the owner's function, and nothing else: no bypass via the session setting, no
    disabling the trigger, no recent rows."""
    role = f"it_app_{uuid.uuid4().hex[:8]}"
    password = uuid.uuid4().hex
    async with engine.connect() as owner:
        try:
            await owner.execute(text(f"CREATE ROLE {role} LOGIN PASSWORD '{password}'"))
        except DBAPIError:
            pytest.skip("the test database role may not create roles")
        await owner.run_sync(lambda conn: grant_app_role(conn, role))
        await owner.commit()
    url = engine.url.set(username=role, password=password)
    app_engine = create_async_engine(url)
    try:
        async with app_engine.connect() as app:
            await app.execute(
                text(
                    "INSERT INTO audit_logs (action, entity_type, changes, at)"
                    " VALUES ('it.rol', 'it', '{}', :at)"
                ),
                {"at": utcnow() - timedelta(days=900)},
            )
            await app.commit()
            for statement in (
                "DELETE FROM audit_logs WHERE action = 'it.rol'",
                "ALTER TABLE audit_logs DISABLE TRIGGER audit_logs_append_only",
                "TRUNCATE audit_logs",
            ):
                with pytest.raises(DBAPIError):
                    await app.execute(text(statement))
                await app.rollback()
            await app.execute(text("SELECT set_config('cssthema.allow_mutation', 'on', true)"))
            with pytest.raises(DBAPIError):
                await app.execute(
                    text("UPDATE audit_logs SET action = 'x' WHERE action = 'it.rol'")
                )
            await app.rollback()
            with pytest.raises(DBAPIError, match="last 7 days"):
                await app.execute(
                    text("SELECT cssthema_prune_audit(:c)"), {"c": utcnow() - timedelta(days=1)}
                )
            await app.rollback()
            removed = (
                await app.execute(
                    text("SELECT cssthema_prune_audit(:c)"), {"c": utcnow() - timedelta(days=800)}
                )
            ).scalar_one()
            assert removed >= 1
            await app.commit()
    finally:
        await app_engine.dispose()
        async with engine.connect() as owner:
            for statement in (
                f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {role}",
                f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {role}",
                f"REVOKE ALL ON SCHEMA public FROM {role}",
                f"REVOKE ALL ON FUNCTION cssthema_prune_audit(timestamptz) FROM {role}",
            ):
                await owner.execute(text(statement))
            await owner.execute(text(f"DROP ROLE {role}"))
            await owner.commit()
