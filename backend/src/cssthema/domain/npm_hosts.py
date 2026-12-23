"""Proxy hosts uit de NPM-API (GET /api/nginx/proxy-hosts) lezen: namen, aan/uit en de regel.

Zuivere logica; het ophalen (inloggen met 2FA) staat in `services/npm_service.py`.
"""

import re
from dataclasses import dataclass
from typing import Any, Literal

from cssthema.domain.hosts import normalize_hostname, per_app_marker

RuleState = Literal["active", "outdated", "old", "none"]

# `$ct_host` sinds de hostnaamcontrole; `$host` in blokken van daarvoor (verouderd: opnieuw
# kopiëren).
_HOST_RULE = re.compile(r"/host/\$ct_host\.(css|js)")
_OUTDATED_RULE = re.compile(r"/host/\$host\.(css|js)")
_OLD_RULE = re.compile(r"sub_filter[^;]*\.(css|js)", re.IGNORECASE)


@dataclass(frozen=True)
class NpmHost:
    id: int
    hostnames: tuple[str, ...]
    enabled: bool
    forward: str
    rule: RuleState


def rule_state(advanced: str) -> RuleState:
    """`active`: de regel van LookForge (`/host/$ct_host.css`) of het vaste blok per host (knop
    NPM-config, `data-cssthema="vast-…"`); `outdated`: de regel van vóór de hostnaamcontrole
    (`$host` in plaats van `$ct_host`), opnieuw kopiëren; `old`: een eigen sub_filter naar een
    .css/.js (zoals vroeger); `none`: niets."""
    if _HOST_RULE.search(advanced) or per_app_marker(advanced):
        return "active"
    if _OUTDATED_RULE.search(advanced):
        return "outdated"
    if _OLD_RULE.search(advanced):
        return "old"
    return "none"


def parse_hosts(raw: Any) -> list[NpmHost]:
    """Het antwoord van NPM naar NpmHost; wat niet klopt (geen lijst, rare namen) slaan we over."""
    if not isinstance(raw, list):
        return []
    result: list[NpmHost] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        names: list[str] = []
        for name in item.get("domain_names") or []:
            if not isinstance(name, str) or "*" in name:
                continue
            try:
                names.append(normalize_hostname(name))
            except ValueError:
                continue
        if not names:
            continue
        scheme = str(item.get("forward_scheme") or "http")
        forward = f"{scheme}://{item.get('forward_host', '')}:{item.get('forward_port', '')}"
        advanced = item.get("advanced_config")
        result.append(
            NpmHost(
                id=int(item.get("id") or 0),
                hostnames=tuple(dict.fromkeys(names)),
                enabled=bool(item.get("enabled", True)),
                forward=forward,
                rule=rule_state(advanced if isinstance(advanced, str) else ""),
            )
        )
    result.sort(key=lambda h: h.hostnames[0])
    return result
