"""Wat elke servicefunctie nodig heeft: sessie, instellingen, actor en CSS-levering."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from cssthema.config import Settings

if TYPE_CHECKING:
    from cssthema.services.css_delivery import CssDelivery


@dataclass(frozen=True, slots=True)
class Actor:
    """Wie de actie uitvoert, voor `created_by`/`updated_by` en de audit-log."""

    user_id: uuid.UUID
    display_name: str
    ip: str | None = None
    user_agent: str | None = None
    request_id: str | None = None
    # Gezet als de request met een API-key kwam (audit_logs.actor_api_key_id).
    api_key_id: uuid.UUID | None = None
    # Mag scripts en de scripts van host-koppelingen wijzigen (services/script_rights.py):
    # in het dashboard alleen een Admin met een sessie; CLI's en interne taken wel.
    may_change_scripts: bool = True
    # Gaf zonet opnieuw wachtwoord en MFA-code (domain/auth/confirmation.py); zonder login
    # (AUTH_MODE=geen) valt er niets te bevestigen.
    confirmed: bool = True
    # Mag iets live zetten of weghalen (services/publish_rights.py): met een API-key alleen
    # met de scope themes:publish.
    may_publish: bool = True


@dataclass(frozen=True, slots=True)
class ServiceContext:
    session: AsyncSession
    settings: Settings
    actor: Actor
    delivery: "CssDelivery"

    async def release_connection(self) -> None:
        """Vóór traag werk zonder database (een pagina ophalen, de AI): bewaart wat er openstaat
        en geeft de verbinding terug aan de pool. De sessie neemt zelf een nieuwe zodra ze er
        weer een nodig heeft; objecten die al geladen zijn, blijven bruikbaar."""
        await self.session.commit()


def utcnow() -> datetime:
    return datetime.now(UTC)
