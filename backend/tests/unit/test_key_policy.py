"""Elk beschermd endpoint maakt een bewuste keuze: een scope voor API-keys, of alleen sessie."""

from typing import Any

from cssthema.api import key_policy
from cssthema.db.models.enums import ApiKeyScope
from cssthema.main import create_app

# Zonder aanmelding (geen key nodig) of publiek.
# Zonder login (ook het aanmeldscherm): /meta en het logo en de achtergrond van het dashboard.
PUBLIC_PREFIXES = ("/api/v1/meta", "/api/v1/appearance/")
# Bewust alleen met een aangemelde sessie in het dashboard: nooit met een API-key.
SESSION_ONLY = {
    "account_language_update",
    "api_keys_create",
    "api_keys_list",
    "api_keys_rename",
    "api_keys_revoke",
    "auth_confirm",
    "auth_local_enable",
    "auth_login",
    "auth_logins",
    "auth_logout",
    "auth_logout_everywhere",
    "auth_me",
    "auth_mfa_confirm",
    "auth_mfa_start",
    "auth_oidc_callback",
    "auth_oidc_start",
    "auth_password",
    "auth_sso_link",
    "auth_sso_reauth",
    "auth_sso_unlink",
    "hosts_bulk",
    "hosts_check",
    "hosts_create",
    "hosts_delete",
    "hosts_drift_accept",
    "hosts_forget_all_seen",
    "hosts_forget_seen",
    "hosts_huisstijl",
    "hosts_huisstijl_updates_apply",
    "hosts_import",
    "hosts_npm_fetch",
    "hosts_update",
    "language_default_get",
    "language_default_update",
    "ntfy_settings_get",
    "ntfy_settings_update",
    "snow_get",
    "snow_update",
    "appearance_get",
    "appearance_update",
    "appearance_image_put",
    "appearance_image_delete",
    "ntfy_test",
    "over_crashlog",
    "over_crashlog_clear",
    "over_crashlog_export",
    "over_crashlog_update",
    "over_get",
    "over_releases",
    "over_settings_update",
    "over_update_start",
    "over_update_status",
    "plugins_disabled",
    "plugins_list",
    "plugins_update",
    "scripts_delete",
    "scripts_upload",
    "sso_settings_get",
    "sso_settings_put",
    "sso_settings_test",
    "themaset_get",
    "themaset_host_delete",
    "themaset_host_npm",
    "themaset_host_put",
    "themaset_settings_update",
    "users_create",
    "users_list",
    "users_logins",
    "users_new_password",
    "users_reset_mfa",
    "users_sso_unlink",
    "users_update",
}


def _protected_operations() -> dict[str, str]:
    schema: dict[str, Any] = create_app().openapi()
    found = {}
    for path, operations in schema["paths"].items():
        if not path.startswith("/api/v1/") or path.startswith(PUBLIC_PREFIXES):
            continue
        for method, operation in operations.items():
            found[operation["operationId"]] = f"{method.upper()} {path}"
    return found


def test_every_protected_endpoint_has_an_explicit_key_policy() -> None:
    operations = _protected_operations()
    undecided = sorted(
        f"{op} ({where})"
        for op, where in operations.items()
        if op not in key_policy.KEY_SCOPES and op not in SESSION_ONLY
    )
    assert not undecided, "Kies een scope in api/key_policy.py of zet het in SESSION_ONLY"
    assert not set(key_policy.KEY_SCOPES) & SESSION_ONLY
    stale = (set(key_policy.KEY_SCOPES) | SESSION_ONLY) - set(operations)
    assert not stale


def test_unknown_endpoint_refuses_every_key() -> None:
    assert not key_policy.allows("nieuw_endpoint", [scope.value for scope in ApiKeyScope])
    assert not key_policy.allows(None, [scope.value for scope in ApiKeyScope])


def test_push_scope_opens_only_the_agent_push() -> None:
    opened = {op for op in key_policy.KEY_SCOPES if key_policy.allows(op, ["snapshots:push"])}
    assert opened == {"agent_snapshots_push"}


def test_reading_scopes_never_open_a_write() -> None:
    schema: dict[str, Any] = create_app().openapi()
    methods = {
        operation["operationId"]: method
        for operations in schema["paths"].values()
        for method, operation in operations.items()
    }
    for op in key_policy.KEY_SCOPES:
        if key_policy.allows(op, ["themes:read", "services:read", "audit:read"]):
            assert methods[op] == "get", op
