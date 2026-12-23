"""Audit-log: elke muterende actie schrijft een rij in dezelfde transactie (docs/02 § 3.7).

`changes` blijft compact (`{"version": 8}`, `{"slug": [oud, nieuw]}`): nooit volledige
CSS of geheimen (docs/03 § 4.13). Autosaves van de draft worden niet gelogd.
"""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from cssthema.db.models import AuditLog
from cssthema.services.context import ServiceContext, utcnow

# The database function never removes rows of the last 7 days (migration 0012).
MIN_RETENTION_DAYS = 7


def record(
    ctx: ServiceContext,
    action: str,
    *,
    entity_id: uuid.UUID | None,
    changes: dict[str, Any] | None = None,
    entity_type: str = "theme",
) -> None:
    actor = ctx.actor
    ctx.session.add(
        AuditLog(
            actor_user_id=actor.user_id,
            actor_api_key_id=actor.api_key_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            ip=actor.ip,
            user_agent=actor.user_agent,
            request_id=actor.request_id,
            changes=changes or {},
        )
    )


async def prune(session: AsyncSession, retention_days: int) -> int:
    """Verwijdert audit-rijen ouder dan `retention_days` (0 = niets). Geeft het aantal terug.

    audit_logs is append-only (trigger); alleen de functie `cssthema_prune_audit` van de
    eigenaar mag wissen (migratie 0012), en nooit rijen van de laatste 7 dagen.
    """
    if retention_days <= 0:
        return 0
    retention_days = max(retention_days, MIN_RETENTION_DAYS)
    cutoff = utcnow() - timedelta(days=retention_days)
    result = await session.execute(text("SELECT cssthema_prune_audit(:cutoff)"), {"cutoff": cutoff})
    removed = int(result.scalar_one() or 0)
    if removed:
        # Het wissen zelf blijft zichtbaar in het logboek.
        session.add(
            AuditLog(
                action="audit.prune",
                entity_type="audit",
                changes={"removed": removed, "older_than_days": retention_days},
            )
        )
    await session.commit()
    return removed
