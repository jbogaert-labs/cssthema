"""Eén instelling tegelijk wijzigen.

Instellingen staan als JSON in één rij per onderwerp. Wie leest, wijzigt en opnieuw schrijft,
neemt eerst dit slot: een tweede wijziging op hetzelfde moment wacht dan tot de eerste bewaard is,
ook als de rij nog niet bestaat. Zo gaat er geen verloren.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cssthema.db.models import Setting


async def locked_setting(session: AsyncSession, key: str) -> Setting | None:
    """De rij zoals ze nu is, op slot tot de commit of rollback."""
    await hold(session, key)
    return await session.get(Setting, key, populate_existing=True)


async def hold(session: AsyncSession, name: str) -> None:
    """Het slot zelf, op een naam: voor een controle en een wijziging die bij elkaar horen."""
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(name))))
