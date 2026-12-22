"""Plugin Sneeuw: per thema eff-winter in /host/<host>.js, en uit = nergens meer."""

import uuid
from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine

from cssthema import plugins
from cssthema.db.models import Setting
from cssthema.services import sneeuw
from tests.integration.conftest import Api

SNOW = "/api/v1/settings/snow"
WINTER = "/* eff-winter uit de test */\n"


@pytest.fixture(autouse=True)
async def clean(engine: AsyncEngine) -> AsyncIterator[None]:
    async def clear() -> None:
        async with engine.begin() as conn:
            await conn.execute(delete(Setting).where(Setting.key.in_([sneeuw.KEY, plugins.KEY])))
        plugins.forget()
        sneeuw.forget()

    await clear()
    yield
    await clear()


async def _host(api: Api, styles: list[str], scripts: list[str]) -> str:
    response = await api.client.post(
        "/api/v1/hosts",
        json={
            "hostname": f"sneeuw-{uuid.uuid4().hex[:8]}.example.be",
            "styles": styles,
            "scripts": scripts,
        },
    )
    assert response.status_code == 201, response.text
    return str(response.json()["hostname"])


async def _js(api: Api, host: str) -> str:
    sneeuw.forget()
    plugins.forget()
    return (await api.client.get(f"/host/{host}.js")).text


async def _set(api: Api, *themes: dict[str, Any]) -> dict[str, Any]:
    response = await api.client.put(SNOW, json={"themes": list(themes)})
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


async def test_snow_is_off_until_a_theme_asks_for_it(api: Api) -> None:
    (api.css_dir / "eff-winter.js").write_text(WINTER)
    theme = await api.published_theme(css="a{}")
    host = await _host(api, [theme["slug"]], [])

    assert "eff-winter" not in await _js(api, host)
    assert (await api.client.get(SNOW)).json() == {"themes": []}

    await _set(
        api,
        {"slug": theme["slug"], "enabled": True, "start": "01-01", "end": "12-31", "density": 0.5},
    )
    js = await _js(api, host)
    assert WINTER in js
    assert '"--eff-winter-dichtheid","0.5"' in js
    assert js.index("--winter-periode") < js.index(WINTER)

    # Uit voor het thema: meteen weg, zonder opnieuw te publiceren.
    await _set(api, {"slug": theme["slug"], "enabled": False})
    assert "eff-winter" not in await _js(api, host)


async def test_snow_only_in_its_period(api: Api) -> None:
    (api.css_dir / "eff-winter.js").write_text(WINTER)
    theme = await api.published_theme(css="a{}")
    host = await _host(api, [theme["slug"]], [])
    settings = api.app.state.settings
    await _set(api, {"slug": theme["slug"], "enabled": True, "start": "06-01", "end": "06-30"})
    sneeuw.forget()
    plan = await sneeuw.plan(
        api.app.state.sessionmaker, settings, [theme["slug"]], today=date(2026, 12, 22)
    )
    assert plan.snow is None and plan.allowed
    plan = await sneeuw.plan(
        api.app.state.sessionmaker, settings, [theme["slug"]], today=date(2026, 6, 15)
    )
    assert plan.snow is not None and plan.snow.slug == theme["slug"]
    assert host


async def test_plugin_off_removes_eff_winter_everywhere(api: Api) -> None:
    (api.css_dir / "eff-winter.js").write_text(WINTER)
    (api.css_dir / "algemeen.js").write_text("window.netwerk=1\n")
    theme = await api.published_theme(css="a{}")
    host = await _host(api, [theme["slug"]], ["algemeen", "eff-winter"])
    await _set(api, {"slug": theme["slug"], "enabled": True, "start": "01-01", "end": "12-31"})
    js = await _js(api, host)
    # Met de hand bij de host en via het thema: één keer, met de instellingen ervoor.
    assert js.count(WINTER) == 1
    assert "--winter-periode" in js

    off = await api.client.put("/api/v1/plugins/sneeuw", json={"enabled": False})
    assert off.status_code == 200, off.text
    js = await _js(api, host)
    assert WINTER not in js
    assert "window.netwerk=1" in js
    assert (await api.client.get(SNOW)).status_code == 404


async def test_refuses_bad_settings(api: Api) -> None:
    bad_day = await api.client.put(
        SNOW, json={"themes": [{"slug": "wolk", "start": "02-30", "end": "03-01"}]}
    )
    assert bad_day.status_code == 422
    assert bad_day.json()["code"] == "invalid_period"
    bad_slug = await api.client.put(SNOW, json={"themes": [{"slug": "*/alert(1)"}]})
    assert bad_slug.status_code == 422
    twice = await api.client.put(SNOW, json={"themes": [{"slug": "wolk"}, {"slug": "wolk"}]})
    assert twice.status_code == 422
    too_much = await api.client.put(SNOW, json={"themes": [{"slug": "wolk", "density": 9}]})
    assert too_much.status_code == 422
