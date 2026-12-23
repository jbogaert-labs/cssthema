"""Sneeuw: de plugin die het winter-effect (`eff-winter`) per thema aan- of uitzet.

Een admin kiest in Beheer > Sneeuw per thema: aan of uit (standaard uit), een periode die elk
jaar terugkomt (van-tot, maand-dag, mag over Nieuwjaar lopen) en een hoeveelheid. Laadt een
host een thema met sneeuw aan, dan voegt `/host/<host>.js` het effect zelf toe, met die
instellingen ervoor. Niets hoeft opnieuw gepubliceerd te worden.

De plugin beslist ook over `eff-winter` dat met de hand bij een host staat: staat de plugin uit,
dan laadt het nergens meer.

Bewaard in de tabel `settings`, sleutel `sneeuw`: `{"themas": {"<slug>": {...}}}`.
"""

import json
import re
import time
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from cssthema import plugins
from cssthema.config import Settings
from cssthema.db.models import Setting
from cssthema.domain.css.slugs import SLUG_PATTERN
from cssthema.logging import get_logger
from cssthema.services.setting_lock import locked_setting

log = get_logger(__name__)

KEY = "sneeuw"
PLUGIN = "sneeuw"
SCRIPT = "eff-winter"
CACHE_SECONDS = 5.0
MAX_THEMES = 200
MIN_DENSITY = 0.1
MAX_DENSITY = 3.0
DEFAULT_FROM = "12-01"
DEFAULT_TO = "02-29"

_DAY_RE = re.compile(r"^(\d\d)-(\d\d)$")
_SLUG_RE = re.compile(SLUG_PATTERN)
# Dagen per maand in een schrikkeljaar: 02-29 is een geldige laatste dag.
_DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


@dataclass(frozen=True)
class Snow:
    slug: str
    enabled: bool
    start: str
    end: str
    density: float


def valid_day(value: str) -> bool:
    """Een geldige maand-dag zoals `12-01` (02-29 mag)."""
    match = _DAY_RE.fullmatch(value)
    if match is None:
        return False
    month, day = int(match[1]), int(match[2])
    return 1 <= month <= 12 and 1 <= day <= _DAYS[month - 1]


def _key(value: str) -> int:
    month, day = value.split("-")
    return int(month) * 100 + int(day)


def in_period(start: str, end: str, today: date) -> bool:
    """Valt `today` in de periode (grenzen inbegrepen)? De periode mag over Nieuwjaar lopen."""
    day = today.month * 100 + today.day
    low, high = _key(start), _key(end)
    return low <= day <= high if low <= high else day >= low or day <= high


def near_period(start: str, end: str, today: date) -> bool:
    """In de periode met een dag marge: de bezoeker kan in een andere tijdzone zitten.

    Het script zelf kijkt daarna nog naar de datum van de bezoeker.
    """
    return any(in_period(start, end, today + timedelta(days=shift)) for shift in (-1, 0, 1))


def _parse(slug: str, raw: Any) -> Snow | None:
    if not isinstance(raw, dict):
        return None
    start, end = str(raw.get("van", DEFAULT_FROM)), str(raw.get("tot", DEFAULT_TO))
    if not (valid_day(start) and valid_day(end)):
        start, end = DEFAULT_FROM, DEFAULT_TO
    try:
        density = float(raw.get("dichtheid", 1.0))
    except (TypeError, ValueError):
        density = 1.0
    if density != density:  # NaN
        density = 1.0
    density = min(MAX_DENSITY, max(MIN_DENSITY, density))
    return Snow(slug, bool(raw.get("aan", False)), start, end, round(density, 2))


async def load(session: AsyncSession) -> dict[str, Snow]:
    """Alle bewaarde thema's met hun sneeuw-instelling, op slug."""
    row = await session.get(Setting, KEY, populate_existing=True)
    raw = (row.value or {}).get("themas", {}) if row else {}
    if not isinstance(raw, dict):
        return {}
    result: dict[str, Snow] = {}
    for slug, value in raw.items():
        if not _SLUG_RE.fullmatch(str(slug)):
            continue
        snow = _parse(str(slug), value)
        if snow is not None:
            result[snow.slug] = snow
    return result


async def save(session: AsyncSession, items: list[Snow], *, actor: Any) -> None:
    value = {
        "themas": {
            item.slug: {
                "aan": item.enabled,
                "van": item.start,
                "tot": item.end,
                "dichtheid": item.density,
            }
            for item in items
        }
    }
    row = await locked_setting(session, KEY)
    if row is None:
        session.add(Setting(key=KEY, value=value, updated_by=actor))
    else:
        row.value = value
        row.updated_by = actor
    forget()


# --- bij het samenstellen van /host/<host>.js -----------------------------------------------

_cache: dict[int, tuple[float, bool, dict[str, Snow]]] = {}


def forget() -> None:
    _cache.clear()


async def _state(
    sessionmaker: async_sessionmaker[AsyncSession], settings: Settings
) -> tuple[bool, dict[str, Snow]]:
    """(plugin aan, instellingen), een paar seconden onthouden: dit draait bij elke JS-vraag."""
    cached = _cache.get(id(settings))
    if cached and cached[0] > time.monotonic():
        return cached[1], cached[2]
    try:
        async with sessionmaker() as session:
            on = await plugins.enabled(session, settings, PLUGIN)
            items = await load(session) if on else {}
    except Exception as exc:
        # Geen databank: geen sneeuw, en ook geen eff-winter dat de plugin niet kan toelaten.
        log.warning("snow_load_failed", error=str(exc))
        return False, {}
    _cache[id(settings)] = (time.monotonic() + CACHE_SECONDS, on, items)
    return on, items


@dataclass(frozen=True)
class Plan:
    """Wat `/host/<host>.js` met het winter-effect doet."""

    allowed: bool  # mag eff-winter hier laden (de plugin staat aan)
    snow: Snow | None  # het thema dat sneeuw vraagt (en in zijn periode zit), of None


async def plan(
    sessionmaker: async_sessionmaker[AsyncSession],
    settings: Settings,
    styles: list[str],
    *,
    today: date | None = None,
) -> Plan:
    on, items = await _state(sessionmaker, settings)
    if not on:
        return Plan(False, None)
    day = today or date.today()
    for name in styles:
        snow = items.get(name)
        if snow is not None and snow.enabled and near_period(snow.start, snow.end, day):
            return Plan(True, snow)
    return Plan(True, None)


def setup_script(snow: Snow) -> str:
    """Zet de instellingen van het thema als CSS-variabelen op <html>, vóór eff-winter."""
    period = json.dumps(f"{snow.start} / {snow.end}")
    values = {
        "--winter": "auto",
        "--winter-periode": period,
        "--eff-winter-dichtheid": f"{snow.density:g}",
        "--eff-winter": "1",
    }
    lines = "".join(
        f"s.setProperty({json.dumps(name)},{json.dumps(value)});" for name, value in values.items()
    )
    return (
        f"/* LookForge: snow for the theme {snow.slug} */\n"
        f"(function(){{var s=document.documentElement.style;{lines}}})();\n"
    )
