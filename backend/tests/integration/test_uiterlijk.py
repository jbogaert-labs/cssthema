"""Uiterlijk van LookForge: instellen, afbeeldingen (ook zonder login te lezen) en weigeren."""

from collections.abc import AsyncIterator

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine

from cssthema import plugins
from cssthema.db.models import AppearanceImage, Setting
from cssthema.services import uiterlijk
from tests.integration.conftest import Api

SETTINGS = "/api/v1/settings/appearance"
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64
WEBP = b"RIFF\x24\0\0\0WEBPVP8 " + b"\0" * 64


@pytest.fixture(autouse=True)
async def clean(engine: AsyncEngine) -> AsyncIterator[None]:
    async def clear() -> None:
        async with engine.begin() as conn:
            await conn.execute(delete(AppearanceImage))
            await conn.execute(delete(Setting).where(Setting.key.in_([uiterlijk.KEY, plugins.KEY])))
        plugins.forget()

    await clear()
    yield
    await clear()


async def test_nothing_changes_without_a_choice(api: Api) -> None:
    meta = (await api.client.get("/api/v1/meta")).json()
    assert meta["appearance"] == {
        "accent": None,
        "background_on": True,
        "logo_url": None,
        "background_url": None,
        "has_background": False,
    }
    assert (await api.client.get("/api/v1/appearance/logo")).status_code == 404


async def test_accent_logo_and_background(api: Api) -> None:
    saved = await api.client.put(SETTINGS, json={"accent": "#3B82F6", "background_on": True})
    assert saved.status_code == 200, saved.text
    assert saved.json()["accent"] == "#3b82f6"

    logo = await api.client.put(f"{SETTINGS}/logo", files={"file": ("logo.png", PNG, "image/png")})
    assert logo.status_code == 200, logo.text
    url = logo.json()["logo_url"]
    assert url.startswith("/api/v1/appearance/logo?v=")
    image = await api.client.get(url)
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"
    assert image.headers["x-content-type-options"] == "nosniff"
    assert image.content == PNG
    again = await api.client.get(url, headers={"If-None-Match": image.headers["etag"]})
    assert again.status_code == 304

    # Een achtergrond als .png die in werkelijkheid WebP is: het type komt uit de bytes.
    background = await api.client.put(
        f"{SETTINGS}/achtergrond", files={"file": ("foto.png", WEBP, "image/png")}
    )
    assert background.json()["background_url"]
    assert (await api.client.get(background.json()["background_url"])).headers[
        "content-type"
    ] == "image/webp"

    # Uit: de foto blijft bewaard, maar het dashboard toont hem niet.
    off = await api.client.put(SETTINGS, json={"accent": "#3b82f6", "background_on": False})
    assert off.json()["background_url"] is None
    assert off.json()["has_background"] is True

    # Reset per onderdeel.
    gone = await api.client.delete(f"{SETTINGS}/logo")
    assert gone.json()["logo_url"] is None
    reset = await api.client.put(SETTINGS, json={"accent": None, "background_on": False})
    assert reset.json()["accent"] is None


async def test_refuses_svg_wrong_bytes_large_files_and_bad_colors(api: Api) -> None:
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    refused = await api.client.put(
        f"{SETTINGS}/logo", files={"file": ("logo.png", svg, "image/png")}
    )
    assert refused.status_code == 415
    assert refused.json()["code"] == "image_unsupported"
    too_big = await api.client.put(
        f"{SETTINGS}/logo",
        files={"file": ("logo.png", PNG + b"\0" * (1024 * 1024), "image/png")},
    )
    assert too_big.status_code == 413
    empty = await api.client.put(f"{SETTINGS}/logo", files={"file": ("logo.png", b"", "image/png")})
    assert empty.status_code == 422
    wrong_kind = await api.client.put(
        f"{SETTINGS}/favicon", files={"file": ("x.png", PNG, "image/png")}
    )
    assert wrong_kind.status_code == 422
    color = await api.client.put(SETTINGS, json={"accent": "red", "background_on": True})
    assert color.status_code == 422
    assert color.json()["code"] == "invalid_color"
    assert (await api.client.get("/api/v1/meta")).json()["appearance"]["logo_url"] is None


async def test_plugin_off_looks_as_always(api: Api) -> None:
    await api.client.put(f"{SETTINGS}/logo", files={"file": ("logo.png", PNG, "image/png")})
    await api.client.put(SETTINGS, json={"accent": "#ff0000", "background_on": True})
    off = await api.client.put("/api/v1/plugins/uiterlijk", json={"enabled": False})
    assert off.status_code == 200
    plugins.forget()
    assert (await api.client.get("/api/v1/meta")).json()["appearance"] is None
    assert (await api.client.get("/api/v1/appearance/logo")).status_code == 404
    assert (await api.client.get(SETTINGS)).status_code == 404
