"""Uiterlijk van LookForge: accentkleur, achtergrond en logo van het dashboard zelf.

Een admin kiest in Beheer > Uiterlijk van LookForge een accent (`#rrggbb`), één achtergrondfoto
(met een schakelaar die hem uitzet zonder hem weg te gooien) en een logo voor de kopbalk en het
aanmeldscherm. Zonder keuze verandert er niets. Het dashboard rekent de rest zelf uit (tekst op
knoppen, selectie, contrast van links en randen per modus).

Instellingen in `settings` (sleutel `uiterlijk`), de afbeeldingen in `appearance_images`. Een
afbeelding is PNG, JPEG of WebP, herkend aan de eerste bytes, nooit SVG (kan script bevatten).
"""

import hashlib
import re
import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from cssthema.db.models import AppearanceImage, Setting
from cssthema.services.setting_lock import hold, locked_setting

KEY = "uiterlijk"
PLUGIN = "uiterlijk"

Kind = Literal["logo", "achtergrond"]
KINDS: tuple[Kind, ...] = ("logo", "achtergrond")
MAX_BYTES: dict[str, int] = {"logo": 1024 * 1024, "achtergrond": 5 * 1024 * 1024}

_ACCENT_RE = re.compile(r"^#[0-9a-f]{6}$")


class ImageRefusedError(ValueError):
    """Geen PNG, JPEG of WebP, leeg, of te groot."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def sniff(data: bytes) -> str | None:
    """Het soort afbeelding volgens de eerste bytes; `None` voor al de rest (ook SVG)."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def check_image(kind: str, data: bytes) -> str:
    """Het mime-type van een toegelaten afbeelding, of `ImageRefusedError`."""
    if not data:
        raise ImageRefusedError("empty")
    if len(data) > MAX_BYTES[kind]:
        raise ImageRefusedError("too_large")
    mime = sniff(data)
    if mime is None:
        raise ImageRefusedError("unsupported")
    return mime


def normalize_accent(value: str | None) -> str | None:
    """`#RRGGBB` → `#rrggbb`; leeg → None; al de rest → ValueError."""
    if value is None or not value.strip():
        return None
    accent = value.strip().lower()
    if not _ACCENT_RE.fullmatch(accent):
        raise ValueError(accent)
    return accent


@dataclass(frozen=True)
class Appearance:
    accent: str | None
    background_on: bool
    # Per soort: de eerste tekens van de SHA-256 (voor de URL), of None als er geen is.
    logo: str | None
    background: str | None


async def load(session: AsyncSession) -> Appearance:
    row = await session.get(Setting, KEY, populate_existing=True)
    value = (row.value or {}) if row else {}
    try:
        accent = normalize_accent(value.get("accent"))
    except ValueError:
        accent = None
    rows = await session.execute(select(AppearanceImage.kind, AppearanceImage.sha256))
    images = {str(kind): str(digest)[:16] for kind, digest in rows.tuples()}
    return Appearance(
        accent=accent,
        background_on=bool(value.get("achtergrond_aan", True)),
        logo=images.get("logo"),
        background=images.get("achtergrond"),
    )


async def save(
    session: AsyncSession, *, accent: str | None, background_on: bool, actor: uuid.UUID
) -> None:
    value = {"accent": accent, "achtergrond_aan": background_on}
    row = await locked_setting(session, KEY)
    if row is None:
        session.add(Setting(key=KEY, value=value, updated_by=actor))
    else:
        row.value = value
        row.updated_by = actor


async def image(session: AsyncSession, kind: str) -> AppearanceImage | None:
    return await session.get(AppearanceImage, kind, populate_existing=True)


async def put_image(session: AsyncSession, kind: Kind, data: bytes, *, actor: uuid.UUID) -> str:
    mime = check_image(kind, data)
    digest = hashlib.sha256(data).hexdigest()
    await hold(session, f"{KEY}:{kind}")
    row = await session.get(AppearanceImage, kind, populate_existing=True)
    if row is None:
        session.add(
            AppearanceImage(kind=kind, mime=mime, data=data, sha256=digest, updated_by=actor)
        )
    else:
        row.mime, row.data, row.sha256, row.updated_by = mime, data, digest, actor
    return mime


async def delete_image(session: AsyncSession, kind: Kind) -> bool:
    result = await session.execute(delete(AppearanceImage).where(AppearanceImage.kind == kind))
    return bool(getattr(result, "rowcount", 0))
