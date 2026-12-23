"""Beheer > Sneeuw: per thema het winter-effect aan of uit, met periode en hoeveelheid (Admin)."""

import re

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from cssthema.api.deps import DbSession, client_ip
from cssthema.api.errors import Problem, ProblemError
from cssthema.api.v1.sso_settings import AdminSession
from cssthema.db.models import AuditLog
from cssthema.domain.css.slugs import SLUG_PATTERN
from cssthema.services import sneeuw
from cssthema.services.setting_lock import locked_setting

router = APIRouter(prefix="/settings/snow", tags=["settings"])

_SLUG_RE = re.compile(SLUG_PATTERN)


class SnowTheme(BaseModel):
    slug: str = Field(max_length=128, description="De slug van het thema.")
    enabled: bool = Field(default=False, description="Sneeuw aan voor hosts met dit thema.")
    start: str = Field(default=sneeuw.DEFAULT_FROM, description="Eerste dag, maand-dag (12-01).")
    end: str = Field(default=sneeuw.DEFAULT_TO, description="Laatste dag, maand-dag (02-29).")
    density: float = Field(
        default=1.0,
        ge=sneeuw.MIN_DENSITY,
        le=sneeuw.MAX_DENSITY,
        description="Hoeveelheid: 1 is gewoon, 0.1 heel weinig, 3 veel.",
    )


class SnowSettings(BaseModel):
    themes: list[SnowTheme]


class SnowSettingsUpdate(BaseModel):
    themes: list[SnowTheme] = Field(max_length=sneeuw.MAX_THEMES)


def _view(items: dict[str, sneeuw.Snow]) -> SnowSettings:
    return SnowSettings(
        themes=[
            SnowTheme(
                slug=item.slug,
                enabled=item.enabled,
                start=item.start,
                end=item.end,
                density=item.density,
            )
            for item in sorted(items.values(), key=lambda item: item.slug)
        ]
    )


@router.get("", response_model=SnowSettings, operation_id="snow_get")
async def get_snow(session: DbSession, _: AdminSession) -> SnowSettings:
    """De thema's met een sneeuw-instelling."""
    return _view(await sneeuw.load(session))


@router.put(
    "",
    response_model=SnowSettings,
    operation_id="snow_update",
    responses={422: {"model": Problem, "description": "Ongeldige slug of datum"}},
)
async def update_snow(
    body: SnowSettingsUpdate, request: Request, session: DbSession, user: AdminSession
) -> SnowSettings:
    """De hele lijst bewaren. Hosts volgen binnen een minuut, zonder opnieuw te publiceren."""
    seen: set[str] = set()
    items: list[sneeuw.Snow] = []
    for theme in body.themes:
        slug = theme.slug.strip()
        if not _SLUG_RE.fullmatch(slug) or slug in seen:
            raise ProblemError(
                422,
                "invalid_slug",
                "Ongeldige slug",
                detail=f"'{slug[:64]}' is geen geldige slug of staat er twee keer in.",
            )
        if not (sneeuw.valid_day(theme.start) and sneeuw.valid_day(theme.end)):
            raise ProblemError(
                422,
                "invalid_period",
                "Ongeldige periode",
                detail="Een dag is maand-dag, zoals 12-01 of 02-29.",
            )
        seen.add(slug)
        items.append(
            sneeuw.Snow(slug, theme.enabled, theme.start, theme.end, round(theme.density, 2))
        )
    await locked_setting(session, sneeuw.KEY)
    before = await sneeuw.load(session)
    await sneeuw.save(session, items, actor=user.id)
    after = {item.slug: item for item in items}
    changed = sorted(
        slug for slug in before.keys() | after.keys() if before.get(slug) != after.get(slug)
    )
    if changed:
        session.add(
            AuditLog(
                actor_user_id=user.id,
                action="settings.snow_updated",
                entity_type="setting",
                ip=client_ip(request),
                changes={
                    "themes": changed,
                    "enabled": sorted(s for s in after if after[s].enabled),
                },
            )
        )
    await session.commit()
    sneeuw.forget()
    return _view(await sneeuw.load(session))
