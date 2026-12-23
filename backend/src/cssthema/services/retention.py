"""Opkuis 's nachts door de worker: wat anders altijd blijft groeien.

Wat een gebruiker nog kan terugzetten of nodig hebben (oude versies, verwijderde thema's,
pagina's van ClusterForge), gaat alleen weg als de instelling dat vraagt; 0 bewaart alles. Oude
slug-redirects en bestanden zonder rij in de database dienen nergens meer voor en gaan altijd weg.
"""

import os
import time
from datetime import timedelta
from pathlib import Path

from sqlalchemy import delete, exists, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from cssthema.db.models import Asset, AuditLog, Palette, Service, Theme, ThemeVersion
from cssthema.db.models.theme import ThemeSlugRedirect
from cssthema.logging import get_logger
from cssthema.repositories import themes as theme_repo
from cssthema.services import storage
from cssthema.services.context import utcnow

log = get_logger(__name__)

# Een bestand zonder rij kan van een import zijn die nog loopt; na een dag niet meer.
ORPHAN_AGE_S = 24 * 3600
# Zoveel wezen en meer dan de helft van alles: dan klopt er iets anders niet (een lege of
# teruggezette database), en wissen zou echte bestanden kosten.
SUSPICIOUS_ORPHANS = 100
_CHUNK = 500

# De nieuwste `keep`, de live versie, en elke versie waar een blijvende versie op teruggaat
# (rollback): die laatste kan de database niet missen (vreemde sleutel).
_PRUNE_VERSIONS = text(
    """
    WITH RECURSIVE kept AS (
        SELECT v.id, v.source_version_id FROM theme_versions v
        JOIN themes t ON t.id = v.theme_id
        WHERE v.theme_id = :theme
          AND (v.version_number > t.latest_version_number - :keep
               OR v.id = t.published_version_id)
        UNION
        SELECT v.id, v.source_version_id FROM theme_versions v
        JOIN kept ON kept.source_version_id = v.id
    )
    DELETE FROM theme_versions v
    WHERE v.theme_id = :theme
      AND NOT EXISTS (SELECT 1 FROM kept WHERE kept.id = v.id)
      AND NOT EXISTS (
          SELECT 1 FROM theme_versions other
          WHERE other.source_version_id = v.id AND other.theme_id <> v.theme_id
      )
    RETURNING v.id
    """
)


async def _logged(session: AsyncSession, action: str, removed: int, **changes: int) -> None:
    """Bewaart, met een regel in het logboek als er iets wegging."""
    if removed:
        session.add(
            AuditLog(action=action, entity_type="theme", changes={"removed": removed, **changes})
        )
        log.info(action.replace(".", "_"), removed=removed, **changes)
    await session.commit()


async def prune_versions(session: AsyncSession, keep: int) -> int:
    """Per thema de nieuwste `keep` versies bewaren (0 = alle)."""
    if keep <= 0:
        return 0
    theme_ids = list(
        await session.scalars(select(Theme.id).where(Theme.latest_version_number > keep))
    )
    await session.commit()
    total = 0
    for theme_id in theme_ids:
        # Op slot: een rollback die net naar een oude versie verwijst, wacht of gaat voor.
        await session.execute(select(Theme.id).where(Theme.id == theme_id).with_for_update())
        result = await session.execute(_PRUNE_VERSIONS, {"theme": theme_id, "keep": keep})
        total += len(result.all())
        await session.commit()
    await _logged(session, "theme.versions_prune", total, keep=keep)
    return total


async def prune_redirects(session: AsyncSession) -> int:
    """Redirects die al niet meer werken (ouder dan 90 dagen)."""
    result = await session.execute(
        delete(ThemeSlugRedirect)
        .where(ThemeSlugRedirect.created_at < theme_repo.redirect_cutoff())
        .returning(ThemeSlugRedirect.old_slug)
    )
    removed = len(result.all())
    await session.commit()
    return removed


async def empty_trash(session: AsyncSession, days: int) -> int:
    """Thema's, diensten en paletten die `days` dagen geleden verwijderd zijn, definitief weg
    (0 = nooit). Een palet waar nog een thema of versie naar verwijst, blijft."""
    if days <= 0:
        return 0
    cutoff = utcnow() - timedelta(days=days)
    total = 0
    in_use = or_(
        exists().where(Theme.palette_id == Palette.id),
        exists().where(ThemeVersion.palette_id == Palette.id),
    )
    for statement in (
        delete(Theme).where(Theme.deleted_at < cutoff).returning(Theme.id),
        delete(Service).where(Service.deleted_at < cutoff).returning(Service.id),
        delete(Palette).where(Palette.deleted_at < cutoff, ~in_use).returning(Palette.id),
    ):
        result = await session.execute(statement, execution_options={"synchronize_session": False})
        total += len(result.all())
    await _logged(session, "theme.trash_empty", total, days=days)
    return total


def _old_files(root: Path, before: float) -> tuple[list[str], int]:
    """(bestanden in assets/ van vóór `before`, aantal bestanden in totaal), als storage_key."""
    old: list[str] = []
    total = 0
    for folder, _dirs, names in os.walk(root / "assets"):
        for name in names:
            path = Path(folder, name)
            total += 1
            try:
                if path.lstat().st_mtime < before:
                    old.append(str(path.relative_to(root)))
            except FileNotFoundError:
                continue
    return old, total


async def remove_orphans(session: AsyncSession, storage_dir: Path) -> int:
    """Bestanden waar geen asset-rij meer bij hoort, bv. na een onderbroken import."""
    old, total = await run_in_threadpool(_old_files, storage_dir, time.time() - ORPHAN_AGE_S)
    orphans: list[str] = []
    for start in range(0, len(old), _CHUNK):
        part = old[start : start + _CHUNK]
        known = set(
            await session.scalars(select(Asset.storage_key).where(Asset.storage_key.in_(part)))
        )
        orphans += [key for key in part if key not in known]
    await session.commit()
    if len(orphans) >= SUSPICIOUS_ORPHANS and len(orphans) * 2 > total:
        log.warning(
            "storage_orphans_kept",
            orphans=len(orphans),
            files=total,
            detail="most stored files are unknown to the database; is it the right database?",
        )
        return 0
    removed = 0
    for start in range(0, len(orphans), _CHUNK):
        # Kijkt onder het slot nog eens of een import het bestand intussen gebruikt.
        removed += await storage.remove_files(session, storage_dir, orphans[start : start + _CHUNK])
    return removed
