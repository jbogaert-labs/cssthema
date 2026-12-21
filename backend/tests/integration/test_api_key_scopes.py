"""Een API-key opent alleen de endpoints van zijn eigen scopes (api/key_policy.py).

De key-eigenaar is hier de admin uit de testinstellingen: zelfs zijn keys mogen geen
gebruikers, instellingen, scripts of host-koppelingen beheren.
"""

import uuid
from collections.abc import AsyncIterator

import pytest

from tests.integration.api_helpers import Api

_created: list[str] = []


@pytest.fixture(autouse=True)
async def revoke_keys(api: Api) -> AsyncIterator[None]:
    """Hoogstens 50 actieve keys per installatie: ruim de keys van elke test op."""
    yield
    while _created:
        await api.client.delete(f"/api/v1/api-keys/{_created.pop()}")


async def _key(api: Api, *scopes: str) -> dict[str, str]:
    response = await api.client.post(
        "/api/v1/api-keys", json={"name": f"it-{uuid.uuid4().hex[:6]}", "scopes": list(scopes)}
    )
    assert response.status_code == 201, response.text
    _created.append(response.json()["id"])
    return {"Authorization": f"Bearer {response.json()['secret']}"}


ADMIN_ONLY = [
    ("GET", "/api/v1/users", None),
    ("GET", "/api/v1/users/logins", None),
    ("PATCH", f"/api/v1/users/{uuid.uuid4()}", {"role": "admin"}),
    ("GET", "/api/v1/over", None),
    ("GET", "/api/v1/plugins", None),
    ("GET", "/api/v1/settings/ntfy", None),
    ("PUT", "/api/v1/settings/taal", {"language": "en"}),
    ("PUT", "/api/v1/themaset/instellingen", {"bron": "https://example.test"}),
    ("PUT", "/api/v1/account/taal", {"language": "en"}),
]


@pytest.mark.parametrize("scope", ["themes:read", "themes:write", "themes:publish", "audit:read"])
async def test_admin_endpoints_refuse_every_key(api: Api, scope: str) -> None:
    headers = await _key(api, scope)
    for method, path, body in ADMIN_ONLY:
        response = await api.client.request(method, path, json=body, headers=headers)
        assert response.status_code == 403, (path, response.text)
        assert response.json()["code"] == "session_required", path


async def test_theme_write_key_cannot_ship_scripts_or_bind_hosts(api: Api) -> None:
    headers = await _key(api, "themes:read", "themes:write", "themes:publish")
    script = await api.client.post(
        "/api/v1/scripts",
        files={"file": ("x.js", b"alert(1)", "text/javascript")},
        data={"name": "it-key-script"},
        headers=headers,
    )
    assert script.status_code == 403
    assert script.json()["code"] == "session_required"
    host = await api.client.post(
        "/api/v1/hosts", json={"hostname": "*", "theme_ids": []}, headers=headers
    )
    assert host.status_code == 403
    assert host.json()["code"] == "session_required"
    # Lezen mag wel: de Zabbix-items lezen de drift en de gezondheid van de hosts.
    for path in ("/api/v1/hosts", "/api/v1/hosts/drift", "/api/v1/scripts"):
        assert (await api.client.get(path, headers=headers)).status_code == 200, path


async def test_publish_needs_its_own_scope(api: Api) -> None:
    theme = await api.create_theme()
    await api.save_draft(theme, ".a{color:red}")
    writer = await _key(api, "themes:read", "themes:write")
    denied = await api.client.post(f"/api/v1/themes/{theme['id']}/publish", json={}, headers=writer)
    assert denied.status_code == 403
    assert denied.json()["code"] == "forbidden_scope"
    publisher = await _key(api, "themes:publish")
    allowed = await api.client.post(
        f"/api/v1/themes/{theme['id']}/publish",
        json={"expected_lock_version": theme["lock_version"]},
        headers=publisher,
    )
    assert allowed.status_code == 201, allowed.text


async def test_push_scope_never_counts_as_write(api: Api) -> None:
    headers = await _key(api, "themes:read", "snapshots:push")
    assert (await api.client.get("/api/v1/themes", headers=headers)).status_code == 200
    write = await api.client.post(
        "/api/v1/themes", json={"name": "x", "slug": f"it-{uuid.uuid4().hex[:6]}"}, headers=headers
    )
    assert write.status_code == 403
    assert write.json()["code"] == "forbidden_scope"


async def test_read_scope_of_one_area_does_not_open_another(api: Api) -> None:
    services = await _key(api, "services:read")
    assert (await api.client.get("/api/v1/services", headers=services)).status_code == 200
    assert (await api.client.get("/api/v1/themes", headers=services)).status_code == 403
    themes = await _key(api, "themes:read")
    assert (await api.client.get("/api/v1/services", headers=themes)).status_code == 403
    assert (await api.client.get("/api/v1/audit", headers=themes)).status_code == 403


async def test_session_still_follows_the_role(api: Api) -> None:
    assert (await api.client.get("/api/v1/users")).status_code == 200
    assert (await api.client.get("/api/v1/system")).status_code == 200
