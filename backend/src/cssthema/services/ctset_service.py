"""Plugin `themaset`: instellingen (tabel `settings`, sleutel `ct_themaset`) en de bestanden
onder `/ct/`. De logica zelf staat in `cssthema.ctset` (puur)."""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cssthema import ctset
from cssthema.db.models import AuditLog, Setting, Theme
from cssthema.repositories import palettes as palette_repo

KEY = "ct_themaset"


async def load_config(session: AsyncSession, *, lock: bool = False) -> ctset.Config:
    """The settings; `lock` for a read-change-save: a second change at the same time waits
    until this transaction ends (also when the row does not exist yet), so neither is lost."""
    if lock:
        await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(KEY))))
    row = await session.get(Setting, KEY, populate_existing=True)
    return ctset.Config.from_json(row.value if row else None)


async def save_config(
    session: AsyncSession,
    config: ctset.Config,
    *,
    actor: uuid.UUID,
    ip: str | None,
    action: str,
    changes: dict[str, Any],
) -> None:
    row = await session.get(Setting, KEY)
    value = config.to_json()
    if row is None:
        session.add(Setting(key=KEY, value=value, updated_by=actor))
    else:
        row.value = value
        row.updated_by = actor
    session.add(
        AuditLog(
            actor_user_id=actor,
            action=action,
            entity_type="setting",
            ip=ip,
            changes=changes,
        )
    )
    await session.commit()


async def themes(session: AsyncSession) -> list[ctset.CtTheme]:
    """Ingebouwde ct-thema's en daarna elk gepubliceerd palet (ingebouwd en eigen)."""
    rows = await palette_repo.list_palettes(session)
    return ctset.all_themes(
        (palette.slug, str(palette.published["name"]), palette.published["tokens"])
        for palette, _ in rows
        if palette.published is not None
    )


async def published_adapters(session: AsyncSession) -> list[str]:
    """Gepubliceerde thema's `ct-adapter-<app>` → `<app>`."""
    slugs = await session.scalars(
        select(Theme.slug).where(
            Theme.deleted_at.is_(None),
            Theme.published_version_id.is_not(None),
            Theme.slug.startswith(ctset.ADAPTER_PREFIX),
        )
    )
    return sorted(
        slug.removeprefix(ctset.ADAPTER_PREFIX)
        for slug in slugs
        if ctset.NAME_RE.fullmatch(slug.removeprefix(ctset.ADAPTER_PREFIX))
    )


async def adapters(session: AsyncSession) -> list[str]:
    return sorted({*ctset.builtin_adapters(), *await published_adapters(session)})
