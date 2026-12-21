"""Wie bepaalt welke JavaScript in elke app draait: alleen een Admin, aangemeld in het dashboard.

Een script draait in de sessie van wie een gethemede app opent (ook een wachtwoordkluis of
clusterbeheer). Scripts uploaden, vervangen of verwijderen, en de scripts van een
host-koppeling wijzigen of live zetten, vraagt daarom de rol Admin en een sessie, geen
API-key. Thema's en CSS blijven voor een Editor.
"""

from cssthema.services.context import ServiceContext
from cssthema.services.errors import ForbiddenRoleError


def require(ctx: ServiceContext) -> None:
    if not ctx.actor.may_change_scripts:
        raise ForbiddenRoleError(
            "Alleen voor admins",
            detail="Scripts en de scripts van een host wijzigen vraagt de rol Admin, "
            "aangemeld in het dashboard.",
        )
