"""Wat een API-key mag: per endpoint (operation_id) de scopes die er toegang toe geven.

Een browsersessie volgt alleen de rol. Een API-key moet daarbovenop een scope hebben die
het endpoint opent: één scope opent nooit meer dan zijn eigen endpoints, en `snapshots:push`
telt nergens als schrijfrecht. Een endpoint dat hier niet staat, weigert elke key (deny by
default): nieuwe endpoints zijn dus pas met een key bruikbaar als iemand ze hier toevoegt.

Bewust alleen met een sessie (staan hier niet): gebruikers, aanmeldingen, API-keys, plugin-
instellingen, Authentik, ntfy, sneeuw, uiterlijk, Over & updates, taal, de themaset, scripts en
host-koppelingen. Scripts en koppelingen bepalen welke JavaScript in elke app draait; daar
hoort een aangemelde persoon bij.
"""

from cssthema.db.models.enums import ApiKeyScope

_R = frozenset({ApiKeyScope.THEMES_READ})
_W = frozenset({ApiKeyScope.THEMES_WRITE})
_P = frozenset({ApiKeyScope.THEMES_PUBLISH})
_SR = frozenset({ApiKeyScope.SERVICES_READ})
_SW = frozenset({ApiKeyScope.SERVICES_WRITE})

KEY_SCOPES: dict[str, frozenset[ApiKeyScope]] = {
    # Lezen van thema's, paletten, scripts, hosts (o.a. de Zabbix-items en scripts/npm).
    "dashboard_get": _R,
    "themes_list": _R,
    "themes_index": _R,
    "themes_search_css": _R,
    "themes_list_local_files": _R,
    "themes_export_all": _R,
    "themes_get": _R,
    "themes_get_draft": _R,
    "themes_list_versions": _R,
    "themes_get_version": _R,
    "themes_diff": _R,
    "themes_export": _R,
    "palettes_list": _R,
    "palettes_get": _R,
    "scripts_list": _R,
    "scripts_get": _R,
    "hosts_list": _R,
    "hosts_options": _R,
    "hosts_npm_config": _R,
    "hosts_npm_overview": _R,
    "hosts_health": _R,
    "hosts_drift": _R,
    "hosts_huisstijl_updates": _R,
    "hosts_huisstijl_package": _R,
    "hosts_huisstijl_emails": _R,
    "hosts_export": _R,
    "preview_stack": _R,
    "preview_usage": _R,
    # Thema's en paletten wijzigen. Alleen concepten: wat live komt of verdwijnt, vraagt ook
    # themes:publish (services/publish_rights.py), en definitief verwijderen een sessie.
    "themes_create": _W,
    "themes_import": _W,
    "themes_import_local_files": _W,
    "themes_bulk_drafts": _W,
    "themes_update": _W,
    "themes_delete": _W,
    "themes_restore": _W,
    "themes_duplicate": _W,
    "themes_update_draft": _W,
    "themes_reset_draft": _W,
    "themes_lint": _W,
    "palettes_create": _W,
    "palettes_update": _W,
    "palettes_delete": _W,
    "palettes_publish": _P,
    "themes_publish": _P,
    "themes_rollback": _P,
    "themes_ai_proposal": frozenset({ApiKeyScope.AI_GENERATE}),
    # Services en pagina's.
    "services_list": _SR,
    "snapshots_document": _SR,
    "snapshots_changes": _SR,
    "snapshots_analysis": _SR,
    "assets_image": _SR,
    "captures_import": _SW,
    "pages_upload": _SW,
    "snapshots_refetch": _SW,
    "snapshots_version_proposal": _SW,
    "services_agent_cleanup": _SW,
    "services_delete": _SW,
    "pages_import_url": frozenset({ApiKeyScope.DISCOVERY_RUN}),
    "agent_snapshots_push": frozenset({ApiKeyScope.SNAPSHOTS_PUSH, ApiKeyScope.SERVICES_WRITE}),
    # Audit-log en systeeminfo (daarnaast moet de eigenaar Admin zijn).
    "audit_list": frozenset({ApiKeyScope.AUDIT_READ}),
    "audit_export": frozenset({ApiKeyScope.AUDIT_READ}),
    "system_info": frozenset({ApiKeyScope.AUDIT_READ}),
}


def scopes_for(operation_id: str | None) -> frozenset[ApiKeyScope]:
    """Scopes die dit endpoint openen; leeg = geen enkele key (alleen met een sessie)."""
    return KEY_SCOPES.get(operation_id or "", frozenset())


def allows(operation_id: str | None, key_scopes: list[str]) -> bool:
    return any(scope.value in key_scopes for scope in scopes_for(operation_id))
