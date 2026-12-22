from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from cssthema import __version__
from cssthema.api.deps import get_current_user, get_session_user
from cssthema.api.v1.uiterlijk import AppearanceView, for_meta
from cssthema.config import Settings
from cssthema.services import sso_settings, taal

router = APIRouter(tags=["meta"])


class MetaInfo(BaseModel):
    name: str
    version: str | None = Field(
        default=None, description="Alleen voor wie aangemeld is: een versie helpt een aanvaller."
    )
    environment: str
    public_base_url: str
    css_max_bytes: int
    ai_enabled: bool = False
    default_language: str = Field(
        default="en", description="Standaardtaal van het dashboard voor wie zelf niets koos."
    )
    appearance: AppearanceView | None = Field(
        default=None,
        description="Uiterlijk van LookForge (accent, achtergrond, logo); null = het eigen.",
    )


async def _default_language(request: Request, settings: Settings) -> str:
    """De standaardtaal; zonder databank (of bij een fout) die uit de omgeving of Engels."""
    try:
        async with request.app.state.sessionmaker() as session:
            return (await taal.default_language(session, settings))[0]
    except Exception:
        return settings.default_language.strip() or taal.FALLBACK


async def _signed_in(request: Request, settings: Settings) -> bool:
    """Aangemeld (sessie, API-key, of AUTH_MODE=geen), zonder te weigeren: /meta is ook voor
    het aanmeldscherm. Zonder databank (of bij een fout): niet aangemeld."""
    try:
        async with request.app.state.sessionmaker() as session:
            effective = await sso_settings.effective(session, settings)
            user = await get_session_user(request, session, effective)
            await get_current_user(user, effective)
    except Exception:
        return False
    return True


@router.get("/meta", response_model=MetaInfo, operation_id="meta_get")
async def get_meta(request: Request) -> MetaInfo:
    settings: Settings = request.app.state.settings
    return MetaInfo(
        name="cssthema",
        version=__version__ if await _signed_in(request, settings) else None,
        environment=settings.environment,
        public_base_url=settings.public_base_url,
        css_max_bytes=settings.css_max_bytes,
        default_language=await _default_language(request, settings),
        appearance=await for_meta(request),
        ai_enabled=bool(
            settings.anthropic_api_key and settings.anthropic_api_key.get_secret_value().strip()
        ),
    )
