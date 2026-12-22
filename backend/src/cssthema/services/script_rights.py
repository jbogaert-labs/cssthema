"""Wie bepaalt welke JavaScript in elke app draait: alleen een Admin, aangemeld in het dashboard,
die zonet opnieuw zijn wachtwoord en MFA-code gaf.

Een script draait in de sessie van wie een gethemede app opent (ook een wachtwoordkluis of
clusterbeheer). Scripts uploaden, vervangen of verwijderen, en de scripts van een
host-koppeling wijzigen of live zetten, vraagt daarom de rol Admin en een sessie, geen
API-key. Thema's en CSS blijven voor een Editor.
"""

from cssthema.services.context import Actor, ServiceContext
from cssthema.services.errors import ConfirmationRequiredError, ForbiddenRoleError


def require(ctx: ServiceContext) -> None:
    require_actor(ctx.actor)


def require_actor(actor: Actor) -> None:
    if not actor.may_change_scripts:
        raise ForbiddenRoleError(
            "Alleen voor admins",
            detail="Scripts en de scripts van een host wijzigen vraagt de rol Admin, "
            "aangemeld in het dashboard.",
        )
    if not actor.confirmed:
        raise ConfirmationRequiredError(
            "Bevestig eerst dat jij het bent",
            detail="Wijzigen welke scripts in je apps draaien vraagt opnieuw je wachtwoord en "
            "MFA-code. Daarna kan je 10 minuten verder.",
        )
