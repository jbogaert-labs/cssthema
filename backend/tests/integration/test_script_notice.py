"""Elke wijziging van de scripts in apps geeft een melding (services/script_notice.py)."""

import json
import uuid

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from cssthema import locales
from cssthema.config import Settings
from cssthema.services import ntfy, script_notice
from tests.integration.api_helpers import Api
from tests.integration.test_ntfy import FakeNtfy, _with_token

HOSTS = "/api/v1/hosts"


@pytest.fixture
def notices(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []
    monkeypatch.setattr(
        ntfy, "event_later", lambda _maker, _settings, item: seen.append(item.body.split("\n")[0])
    )
    return seen


async def _upload(api: Api, name: str, content: bytes, *, replace: bool) -> httpx.Response:
    return await api.client.post(
        "/api/v1/scripts",
        files={"file": (f"{name}.js", content, "text/javascript")},
        data={"name": name, "replace": str(replace).lower()},
    )


async def test_every_script_file_change_is_reported(api: Api, notices: list[str]) -> None:
    name = f"melding-{uuid.uuid4().hex[:8]}"
    assert (await _upload(api, name, b"a();\n", replace=False)).status_code == 201
    for content in (b"b();\n", b"c();\n"):
        assert (await _upload(api, name, content, replace=True)).is_success
    assert (await api.client.delete(f"/api/v1/scripts/{name}")).is_success
    assert notices == [
        f"Script {name}.js is toegevoegd.",
        f"Script {name}.js is vervangen.",
        f"Script {name}.js is vervangen.",
        f"Script {name}.js is verwijderd.",
    ]


async def test_host_bindings_report_other_scripts_only(api: Api, notices: list[str]) -> None:
    host = f"melding-{uuid.uuid4().hex[:8]}.example.be"
    line = f"Andere scripts op: {host}."
    body = {"hostname": host, "styles": ["a"], "scripts": ["algemeen"], "enabled": True}
    made = (await api.client.post(HOSTS, json=body)).json()
    assert notices == [line]
    url = f"{HOSTS}/{made['id']}"
    assert (await api.client.put(url, json={**body, "styles": ["b"]})).is_success
    assert notices == [line]
    assert (await api.client.put(url, json={**body, "scripts": ["x-y"]})).is_success
    bulk = {"hostnames": [host], "action": "add", "kind": "scripts", "name": "z-z"}
    assert (await api.client.post(f"{HOSTS}/bulk", json=bulk)).is_success
    text = json.dumps(
        {"format": "cssthema-hosts", "version": 1, "hosts": [{"hostname": host, "scripts": []}]}
    )
    assert (
        await api.client.post(f"{HOSTS}/import", json={"text": text, "replace": True})
    ).is_success
    assert notices == [line] * 4


def test_hosts_without_a_binding_follow_the_default() -> None:
    changed = script_notice.changed_hosts
    assert changed({"*": ["a"], "x": []}, {"*": ["a"]}) == ["x"]
    assert changed({"*": ["a"], "x": ["a"]}, {"*": ["a"]}) == []
    assert changed({"*": ["a"], "x": []}, {"*": ["b"], "x": []}) == ["*"]


async def test_event_has_no_dedupe_and_follows_the_settings(
    settings: Settings, engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeNtfy()
    real = httpx.AsyncClient

    def client(**kwargs: object) -> httpx.AsyncClient:
        return real(transport=httpx.MockTransport(fake))

    monkeypatch.setattr(ntfy.httpx, "AsyncClient", client)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    item = ntfy.Problem("LookForge: scripts gewijzigd", "Script a.js is vervangen.\nDoor Jan.")
    configured = _with_token(settings)
    assert await ntfy.event(maker, configured, item)
    assert await ntfy.event(maker, configured, item)
    assert len(fake.titles) == 2
    assert not await ntfy.event(maker, settings, item)


def test_texts_are_translated() -> None:
    def english(text: str) -> str | None:
        return locales.translate(text, "en", domain="meldingen")

    assert english("Script a-b.js is vervangen.") == "Script a-b.js was replaced."
    assert english("Andere scripts op: a.be, b.be.") == "Different scripts on: a.be, b.be."
