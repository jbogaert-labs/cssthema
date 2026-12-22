"""Eén melding (plugin ntfy) per wijziging van de JavaScript die in apps draait.

Zo ziet de beheerder het ook als iemand anders het deed. Een gebeurtenis, geen probleem: elke
wijziging geeft een eigen melding, zonder ontdubbelen en zonder "Opgelost". Aanroepen na de
commit; de melding gaat op de achtergrond en houdt het verzoek nooit tegen.
"""

from collections.abc import Collection, Mapping

from cssthema.domain.hosts import DEFAULT_HOST
from cssthema.repositories import hosts as host_repo
from cssthema.services.context import ServiceContext

MAX_NAMES = 10

type LiveScripts = Mapping[str, list[str]]


async def live_scripts(ctx: ServiceContext) -> LiveScripts:
    """Koppeling → scripts die nu live staan (leeg als de koppeling uit staat)."""
    return {
        b.hostname: [str(name) for name in b.scripts] if b.enabled else []
        for b in await host_repo.list_bindings(ctx.session)
    }


def changed_hosts(before: LiveScripts, after: LiveScripts) -> list[str]:
    """Koppelingen waarvan de host andere scripts krijgt; zonder eigen koppeling telt `*`."""
    return [
        name
        for name in sorted({*before, *after})
        if before.get(name, before.get(DEFAULT_HOST, []))
        != after.get(name, after.get(DEFAULT_HOST, []))
    ]


async def hosts(ctx: ServiceContext, before: LiveScripts) -> None:
    """Meldt de hosts die sinds `before` andere scripts krijgen; niets als er geen zijn."""
    names = changed_hosts(before, await live_scripts(ctx))
    if names:
        _send(ctx, f"Andere scripts op: {_listed(names)}.", "/hosts")


def uploaded(ctx: ServiceContext, name: str, *, replaced: bool) -> None:
    if replaced:
        _send(ctx, f"Script {name}.js is vervangen.", "/import")
    else:
        _send(ctx, f"Script {name}.js is toegevoegd.", "/import")


def deleted(ctx: ServiceContext, name: str) -> None:
    _send(ctx, f"Script {name}.js is verwijderd.", "/import")


def themaset(ctx: ServiceContext, hostname: str) -> None:
    _send(ctx, f"Andere scripts in de themaset voor {hostname}.", "/themaset")


def _listed(names: Collection[str]) -> str:
    shown = list(names)[:MAX_NAMES]
    more = len(names) - len(shown)
    return ", ".join(shown) + (f" (+{more})" if more else "")


def _send(ctx: ServiceContext, what: str, path: str) -> None:
    from cssthema.services import ntfy  # lokaal: de plugins importeren de api-laag

    who = ctx.actor.display_name
    ntfy.event_later(
        ctx.delivery.sessionmaker,
        ctx.settings,
        ntfy.Problem(
            "LookForge: scripts gewijzigd",
            f"{what}\nDoor {who}. Klopt dit niet? Kies dan een nieuw wachtwoord en kijk de "
            "scripts na.",
            priority=ntfy.WARNING,
            tags="warning,scroll",
            path=path,
        ),
    )
