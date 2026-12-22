"""Wat live komt of verdwijnt, vraagt met een API-key de scope `themes:publish`.

`api/key_policy.py` opent een endpoint; dezelfde call kan soms een concept bewaren en soms
iets live zetten (importeren met `publish`, de bulk-actie, verwijderen, herstellen, een
andere slug). Daarom staat deze controle in de services, op de plaats waar het gebeurt.
"""

from cssthema.services.context import ServiceContext
from cssthema.services.errors import ForbiddenScopeError, SessionRequiredError


def require(ctx: ServiceContext) -> None:
    if not ctx.actor.may_publish:
        raise ForbiddenScopeError(
            "Scope ontbreekt",
            detail="Dit zet iets live of haalt iets weg dat live is; deze key mist de scope "
            "themes:publish.",
        )


def require_session(ctx: ServiceContext) -> None:
    """Definitief wissen kan niet ongedaan gemaakt worden: nooit met een API-key."""
    if ctx.actor.api_key_id is not None:
        raise SessionRequiredError(
            "Alleen vanuit het dashboard",
            detail="Definitief verwijderen kan niet met een API-key; meld je aan op het dashboard.",
        )
