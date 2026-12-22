"""Beheer > Uiterlijk van LookForge (Admin) en de afbeeldingen ervan (voor iedereen).

Het logo staat ook op het aanmeldscherm; daarom zijn de afbeeldingen zonder login te lezen,
net als /meta. Ze komen alleen uit de databank en zijn altijd PNG, JPEG of WebP.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Path, Request, Response, UploadFile
from pydantic import BaseModel, Field

from cssthema import plugins
from cssthema.api.deps import DbSession, client_ip
from cssthema.api.errors import Problem, ProblemError
from cssthema.api.v1.sso_settings import AdminSession
from cssthema.config import Settings
from cssthema.db.models import AuditLog
from cssthema.services import uiterlijk

# Achter de login (Admin).
router = APIRouter(prefix="/settings/appearance", tags=["settings"])
# Zonder login: het aanmeldscherm toont het logo en de achtergrond ook.
public_router = APIRouter(prefix="/appearance", tags=["meta"])

KindParam = Annotated[uiterlijk.Kind, Path(description="`logo` of `achtergrond`")]
_IMAGE_PATH = "/api/v1/appearance"


class AppearanceView(BaseModel):
    """Wat het dashboard toepast; alles leeg of uit = zoals voorheen."""

    accent: str | None = Field(default=None, description="`#rrggbb`, of null: het eigen accent.")
    background_on: bool = Field(description="De achtergrondfoto staat aan (als er een is).")
    logo_url: str | None = Field(default=None, description="Het logo, of null.")
    background_url: str | None = Field(
        default=None, description="De achtergrond, of null (geen foto, of uitgezet)."
    )
    has_background: bool = Field(
        description="Er is een achtergrondfoto bewaard (ook als hij uit staat)."
    )


class AppearanceUpdate(BaseModel):
    accent: str | None = Field(default=None, max_length=7, description="`#rrggbb` of null.")
    background_on: bool = True


def view(appearance: uiterlijk.Appearance) -> AppearanceView:
    return AppearanceView(
        accent=appearance.accent,
        background_on=appearance.background_on,
        logo_url=f"{_IMAGE_PATH}/logo?v={appearance.logo}" if appearance.logo else None,
        background_url=(
            f"{_IMAGE_PATH}/achtergrond?v={appearance.background}"
            if appearance.background and appearance.background_on
            else None
        ),
        has_background=appearance.background is not None,
    )


async def for_meta(request: Request) -> AppearanceView | None:
    """Voor /meta: het uiterlijk, of None als de plugin uit staat of de databank faalt."""
    settings: Settings = request.app.state.settings
    try:
        async with request.app.state.sessionmaker() as session:
            if not await plugins.enabled(session, settings, uiterlijk.PLUGIN):
                return None
            return view(await uiterlijk.load(session))
    except Exception:
        return None


def _audit(request: Request, user_id: uuid.UUID, changes: dict[str, object]) -> AuditLog:
    return AuditLog(
        actor_user_id=user_id,
        action="settings.appearance_updated",
        entity_type="setting",
        ip=client_ip(request),
        changes=changes,
    )


@router.get("", response_model=AppearanceView, operation_id="appearance_get")
async def get_appearance(session: DbSession, _: AdminSession) -> AppearanceView:
    return view(await uiterlijk.load(session))


@router.put(
    "",
    response_model=AppearanceView,
    operation_id="appearance_update",
    responses={422: {"model": Problem, "description": "Geen kleur in de vorm #rrggbb"}},
)
async def update_appearance(
    body: AppearanceUpdate, request: Request, session: DbSession, user: AdminSession
) -> AppearanceView:
    """Accent en de schakelaar van de achtergrond. Leeg accent = terug naar het eigen accent."""
    try:
        accent = uiterlijk.normalize_accent(body.accent)
    except ValueError:
        raise ProblemError(
            422,
            "invalid_color",
            "Ongeldige kleur",
            detail="Een kleur is # met zes hexadecimale tekens, zoals #3b82f6.",
        ) from None
    await uiterlijk.save(session, accent=accent, background_on=body.background_on, actor=user.id)
    session.add(_audit(request, user.id, {"accent": accent, "background_on": body.background_on}))
    await session.commit()
    return view(await uiterlijk.load(session))


_REFUSED = {
    "empty": ("Leeg bestand", "Het bestand is leeg."),
    "too_large": ("Te groot", "Een logo is hoogstens 1 MB, een achtergrond hoogstens 5 MB."),
    "unsupported": (
        "Geen PNG, JPEG of WebP",
        "Alleen PNG, JPEG of WebP; SVG en andere bestanden worden geweigerd.",
    ),
}


@router.put(
    "/{kind}",
    response_model=AppearanceView,
    operation_id="appearance_image_put",
    responses={
        413: {"model": Problem, "description": "Te groot (logo 1 MB, achtergrond 5 MB)"},
        415: {"model": Problem, "description": "Geen PNG, JPEG of WebP"},
        422: {"model": Problem, "description": "Leeg bestand"},
    },
)
async def put_image(
    kind: KindParam,
    request: Request,
    session: DbSession,
    user: AdminSession,
    file: Annotated[UploadFile, File(description="PNG, JPEG of WebP")],
) -> AppearanceView:
    """Een logo (hoogstens 1 MB) of achtergrond (hoogstens 5 MB) bewaren; vervangt de vorige."""
    data = await file.read(uiterlijk.MAX_BYTES[kind] + 1)
    try:
        mime = await uiterlijk.put_image(session, kind, data, actor=user.id)
    except uiterlijk.ImageRefusedError as refused:
        title, detail = _REFUSED[refused.code]
        status = {"too_large": 413, "unsupported": 415}.get(refused.code, 422)
        raise ProblemError(status, f"image_{refused.code}", title, detail=detail) from None
    session.add(_audit(request, user.id, {kind: f"{mime}, {len(data)} bytes"}))
    await session.commit()
    return view(await uiterlijk.load(session))


@router.delete("/{kind}", response_model=AppearanceView, operation_id="appearance_image_delete")
async def delete_image(
    kind: KindParam, request: Request, session: DbSession, user: AdminSession
) -> AppearanceView:
    """Het logo of de achtergrond weghalen (terug naar het eigen uiterlijk)."""
    if await uiterlijk.delete_image(session, kind):
        session.add(_audit(request, user.id, {kind: "weggehaald"}))
    await session.commit()
    return view(await uiterlijk.load(session))


@public_router.get(
    "/{kind}",
    response_class=Response,
    operation_id="appearance_image_get",
    responses={
        200: {"content": {"image/png": {}, "image/jpeg": {}, "image/webp": {}}},
        404: {"description": "Geen afbeelding, of de plugin staat uit"},
    },
)
async def get_image(kind: KindParam, request: Request, session: DbSession) -> Response:
    """Het logo of de achtergrond van het dashboard (ook op het aanmeldscherm)."""
    settings: Settings = request.app.state.settings
    row = (
        await uiterlijk.image(session, kind)
        if await plugins.enabled(session, settings, uiterlijk.PLUGIN)
        else None
    )
    if row is None:
        return Response(status_code=404, headers={"Cache-Control": "no-store"})
    etag = f'"{row.sha256[:32]}"'
    headers = {
        "Cache-Control": "public, max-age=86400",
        "ETag": etag,
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Content-Disposition": "inline",
    }
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(row.data, media_type=row.mime, headers=headers)
