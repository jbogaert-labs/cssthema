"""Een API-key opent alleen de endpoints van zijn eigen scopes (api/key_policy.py).

De key-eigenaar is hier de admin uit de testinstellingen: zelfs zijn keys mogen geen
gebruikers, instellingen, scripts of host-koppelingen beheren.
"""

import uuid
from collections.abc import AsyncIterator

import httpx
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
    ("POST", "/api/v1/users", {"email": "key@example.test", "role": "admin"}),
    ("POST", f"/api/v1/users/{uuid.uuid4()}/password", None),
    ("POST", f"/api/v1/users/{uuid.uuid4()}/mfa-reset", None),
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


WRITER = ("themes:read", "themes:write")


async def _live_state(api: Api, theme_id: str) -> tuple[str, int | None, bool]:
    view = (await api.client.get(f"/api/v1/themes/{theme_id}")).json()
    live = view["published_version"]
    return view["slug"], live and live["version_number"], view["deleted_at"] is not None


def _forbidden(response: httpx.Response, code: str = "forbidden_scope") -> None:
    assert response.status_code == 403, response.text
    assert response.json()["code"] == code


async def test_write_key_cannot_import_something_live(api: Api) -> None:
    writer = await _key(api, *WRITER)
    live = await api.published_theme(".a{color:red}")
    before = await _live_state(api, live["id"])
    for data in (
        {"publish": "true", "on_conflict": "rename"},
        {"publish": "true", "on_conflict": "new_version"},
    ):
        _forbidden(
            await api.client.post(
                "/api/v1/themes/import",
                files={"file": (f"{live['slug']}.css", b".b{color:blue}", "text/css")},
                data=data,
                headers=writer,
            )
        )
    # Een bundel zet standaard zijn live versie weer live.
    bundle = await api.client.get(f"/api/v1/themes/{live['id']}/export?format=bundle")
    upload = {"file": ("x.cssthema.zip", bundle.content, "application/zip")}
    _forbidden(await api.client.post("/api/v1/themes/import", files=upload, headers=writer))
    assert await _live_state(api, live["id"]) == before
    draft = await api.client.post(
        "/api/v1/themes/import", files=upload, data={"publish": "false"}, headers=writer
    )
    assert draft.status_code == 201, draft.text
    assert draft.json()["published_version"] is None


async def test_write_key_cannot_import_local_files_live(api: Api) -> None:
    writer = await _key(api, *WRITER)
    slug = f"it-{uuid.uuid4().hex[:8]}"
    (api.css_dir / f"{slug}.css").write_text(".a{color:red}")
    url = "/api/v1/themes/local-files/import"
    _forbidden(await api.client.post(url, json={"names": [f"{slug}.css"]}, headers=writer))
    assert (api.css_dir / f"{slug}.css").is_file()
    draft = await api.client.post(
        url, json={"names": [f"{slug}.css"], "publish": False}, headers=writer
    )
    assert draft.status_code == 200, draft.text
    assert draft.json()["imported"][0]["published_version"] is None


async def test_write_key_cannot_publish_in_bulk(api: Api) -> None:
    writer = await _key(api, *WRITER)
    theme = await api.published_theme(".a{color:red}")
    await api.save_draft(theme, ".a{color:blue}")
    themes = [{"id": theme["id"], "lock_version": theme["lock_version"]}]
    url = "/api/v1/themes/bulk-drafts"
    for dry_run in (True, False):
        body = {"action": "publish", "dry_run": dry_run, "themes": themes}
        _forbidden(await api.client.post(url, json=body, headers=writer))
    assert (await _live_state(api, theme["id"]))[1] == 1
    discard = await api.client.post(
        url, json={"action": "discard", "dry_run": False, "themes": themes}, headers=writer
    )
    assert discard.status_code == 200 and discard.json()["done"] == 1


async def test_write_key_cannot_remove_restore_or_rename_a_live_theme(api: Api) -> None:
    writer = await _key(api, *WRITER)
    publisher = await _key(api, *WRITER, "themes:publish")
    theme = await api.published_theme(".a{color:red}")
    url = f"/api/v1/themes/{theme['id']}"
    before = await _live_state(api, theme["id"])
    _forbidden(await api.client.delete(url, headers=writer))
    lock = {"If-Match": f'"lv-{theme["lock_version"]}"'}
    renamed = {"slug": f"{theme['slug']}-x"}
    _forbidden(await api.client.patch(url, json=renamed, headers={**writer, **lock}))
    assert await _live_state(api, theme["id"]) == before

    assert (await api.client.delete(url, headers=publisher)).status_code == 204
    _forbidden(await api.client.post(f"{url}/restore", headers=writer))
    assert (await api.client.post(f"{url}/restore", headers=publisher)).status_code == 200


async def test_write_key_cannot_publish_or_remove_a_live_palette(api: Api) -> None:
    writer = await _key(api, *WRITER)
    publisher = await _key(api, *WRITER, "themes:publish")
    body = {"name": "Sleutelpalet", "tokens": {"bg": "#010203"}}
    made = (await api.client.post("/api/v1/palettes", json=body, headers=writer)).json()
    url = f"/api/v1/palettes/{made['id']}"
    _forbidden(await api.client.post(f"{url}/publish", headers=writer))
    assert (await api.client.post(f"{url}/publish", headers=publisher)).status_code == 200
    _forbidden(await api.client.delete(url, headers=writer))
    assert (await api.client.delete(url, headers=publisher)).status_code == 204


async def test_permanent_delete_needs_a_session(api: Api) -> None:
    publisher = await _key(api, *WRITER, "themes:publish")
    theme = await api.create_theme()
    url = f"/api/v1/themes/{theme['id']}"
    _forbidden(await api.client.delete(f"{url}?hard=true", headers=publisher), "session_required")
    assert (await api.client.get(url)).status_code == 200
    assert (await api.client.delete(f"{url}?hard=true")).status_code == 204


async def test_write_key_still_manages_drafts(api: Api) -> None:
    writer = await _key(api, *WRITER)
    theme = await api.create_theme()
    url = f"/api/v1/themes/{theme['id']}"
    lock = {"If-Match": f'"lv-{theme["lock_version"]}"'}
    renamed = await api.client.patch(
        url, json={"slug": f"{theme['slug']}-x"}, headers={**writer, **lock}
    )
    assert renamed.status_code == 200, renamed.text
    assert (await api.client.delete(url, headers=writer)).status_code == 204
    assert (await api.client.post(f"{url}/restore", headers=writer)).status_code == 200


async def test_write_key_cannot_take_over_a_redirected_name(api: Api) -> None:
    writer = await _key(api, *WRITER)
    theme = await api.published_theme(".a{color:red}")
    old = theme["slug"]
    lock = {"If-Match": f'"lv-{theme["lock_version"]}"'}
    moved = await api.client.patch(
        f"/api/v1/themes/{theme['id']}", json={"slug": f"{old}-x"}, headers=lock
    )
    assert moved.status_code == 200, moved.text
    body = {"name": "x", "slug": old}
    _forbidden(await api.client.post("/api/v1/themes", json=body, headers=writer))
