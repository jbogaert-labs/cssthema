"""Alleen een Admin bepaalt welke JavaScript in elke app draait (services/script_rights.py).

Een Editor beheert thema's en de CSS van hosts, maar geen scripts: uploaden, vervangen,
verwijderen, scripts aan een host koppelen of een koppeling met scripts aanzetten.
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from cssthema.config import Settings
from cssthema.db.models import HostBinding, Setting
from cssthema.db.models.enums import UserRole
from cssthema.main import create_app
from cssthema.services import accounts, ctset_service
from tests.integration.api_helpers import Api
from tests.integration.test_oidc import PASSWORD, _fresh_code, _local_login, _ready_local

PREFIX = "it-rights-"


@pytest.fixture
async def editor(settings: Settings, engine: AsyncEngine, api: Api) -> AsyncIterator[AsyncClient]:
    """Een aangemelde Editor, op dezelfde database en css-files-map als `api` (de admin)."""
    async with _signed_in(settings, engine, api, UserRole.EDITOR) as (client, _, _):
        yield client


@asynccontextmanager
async def _signed_in(
    settings: Settings, engine: AsyncEngine, api: Api, role: UserRole
) -> AsyncIterator[tuple[AsyncClient, str, str]]:
    app = create_app(
        settings.model_copy(update={"auth_mode": "lokaal", "css_files_dir": api.css_dir}),
        css_refresh_transport=httpx.MockTransport(lambda _: httpx.Response(204)),
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        email, secret = await _ready_local(engine, mfa=True)
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            user = await accounts.find_local(session, email)
            assert user is not None
            user.role = role
            await session.commit()
        await _local_login(client, engine, email, secret)
        assert secret is not None
        yield client, email, secret
    async with engine.begin() as conn:
        await conn.execute(delete(HostBinding).where(HostBinding.hostname.startswith(PREFIX)))
        await conn.execute(delete(Setting).where(Setting.key == ctset_service.KEY))


def _host() -> str:
    return f"{PREFIX}{uuid.uuid4().hex[:8]}.example.be"


def _refused(response: httpx.Response) -> None:
    assert response.status_code == 403, response.text
    assert response.json()["code"] == "forbidden_role"


async def _upload(client: AsyncClient, name: str, *, replace: bool = False) -> httpx.Response:
    return await client.post(
        "/api/v1/scripts",
        files={"file": (f"{name}.js", b"console.log(1);\n", "text/javascript")},
        data={"name": name, "replace": str(replace).lower()},
    )


async def test_editor_cannot_upload_replace_or_delete_scripts(
    api: Api, editor: AsyncClient
) -> None:
    _refused(await _upload(editor, "it-rights-nieuw"))
    assert (await _upload(api.client, "it-rights-live")).status_code == 201
    _refused(await _upload(editor, "it-rights-live", replace=True))
    _refused(await editor.delete("/api/v1/scripts/it-rights-live"))
    # Lezen mag wel.
    assert (await editor.get("/api/v1/scripts/it-rights-live")).status_code == 200


async def test_editor_manages_css_of_hosts_but_not_their_scripts(
    api: Api, editor: AsyncClient
) -> None:
    hostname = _host()
    _refused(
        await editor.post("/api/v1/hosts", json={"hostname": hostname, "scripts": ["algemeen"]})
    )
    created = await editor.post("/api/v1/hosts", json={"hostname": hostname, "styles": ["a"]})
    assert created.status_code == 201, created.text
    binding_id = created.json()["id"]
    styles_only = await editor.put(
        f"/api/v1/hosts/{binding_id}", json={"hostname": hostname, "styles": ["a", "b"]}
    )
    assert styles_only.status_code == 200, styles_only.text
    _refused(
        await editor.put(
            f"/api/v1/hosts/{binding_id}",
            json={"hostname": hostname, "styles": ["a"], "scripts": ["algemeen"]},
        )
    )
    _refused(
        await editor.post(
            "/api/v1/hosts/bulk",
            json={"action": "add", "kind": "scripts", "name": "algemeen", "hostnames": [hostname]},
        )
    )
    _refused(
        await editor.post(
            "/api/v1/hosts/import",
            json={
                "text": f"# {hostname}\nsub_filter '</head>' '<script src=\"https://css.example.be/algemeen.js\"></script></head>';",
                "replace": True,
            },
        )
    )


async def test_editor_cannot_turn_on_or_move_a_binding_with_scripts(
    api: Api, editor: AsyncClient
) -> None:
    hostname = _host()
    created = await api.client.post(
        "/api/v1/hosts",
        json={"hostname": hostname, "styles": ["a"], "scripts": ["algemeen"], "enabled": False},
    )
    assert created.status_code == 201, created.text
    binding_id = created.json()["id"]
    body = {"hostname": hostname, "styles": ["a"], "scripts": ["algemeen"]}
    _refused(await editor.put(f"/api/v1/hosts/{binding_id}", json={**body, "enabled": True}))
    _refused(
        await editor.post("/api/v1/hosts/bulk", json={"action": "enable", "hostnames": [hostname]})
    )
    _refused(
        await editor.put(
            f"/api/v1/hosts/{binding_id}", json={**body, "hostname": _host(), "enabled": False}
        )
    )
    # Dezelfde scripts, alleen de CSS: mag wel.
    same = await editor.put(
        f"/api/v1/hosts/{binding_id}",
        json={**body, "styles": ["a", "b"], "enabled": False},
    )
    assert same.status_code == 200, same.text


async def test_editor_cannot_add_scripts_to_the_theme_set(api: Api, editor: AsyncClient) -> None:
    host = _host()
    _refused(await editor.put(f"/api/v1/themaset/hosts/{host}", json={"extra_js": ["it-x"]}))
    css_only = await editor.put(f"/api/v1/themaset/hosts/{host}", json={"standaard": "wolk"})
    assert css_only.status_code == 200, css_only.text
    admin = await api.client.put(f"/api/v1/themaset/hosts/{host}", json={"extra_js": ["it-x"]})
    assert admin.status_code == 200, admin.text
    # De Editor mag de CSS van die host nog wijzigen zolang de scripts gelijk blijven.
    again = await editor.put(
        f"/api/v1/themaset/hosts/{host}", json={"standaard": "licht", "extra_js": ["it-x"]}
    )
    assert again.status_code == 200, again.text


async def _create(client: AsyncClient, hostname: str, **extra: object) -> str:
    created = await client.post("/api/v1/hosts", json={"hostname": hostname, **extra})
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


async def test_editor_cannot_let_a_host_fall_back_to_scripts_of_the_default(
    api: Api, editor: AsyncClient
) -> None:
    default_id = await _create(api.client, "*", styles=["a"], scripts=["algemeen"])
    plain, off, same = _host(), _host(), _host()
    plain_id = await _create(editor, plain, styles=["a"])
    off_id = await _create(editor, off, styles=["a"], enabled=False)
    same_id = await _create(api.client, same, styles=["b"], scripts=["algemeen"])
    for binding_id in (plain_id, off_id):
        _refused(await editor.delete(f"/api/v1/hosts/{binding_id}"))
    _refused(
        await editor.put(f"/api/v1/hosts/{plain_id}", json={"hostname": _host(), "styles": ["a"]})
    )
    names = {b["hostname"] for b in (await api.client.get("/api/v1/hosts")).json()}
    assert {plain, off, same} <= names
    # Dezelfde scripts als `*`: er verandert niets, dus dat mag.
    assert (await editor.delete(f"/api/v1/hosts/{same_id}")).status_code == 204
    # Een admin mag het wel.
    assert (await api.client.delete(f"/api/v1/hosts/{off_id}")).status_code == 204
    # Staat `*` uit of heeft het geen scripts, dan komt er niets bij.
    off_default = await api.client.put(
        f"/api/v1/hosts/{default_id}",
        json={"hostname": "*", "styles": ["a"], "scripts": ["algemeen"], "enabled": False},
    )
    assert off_default.status_code == 200, off_default.text
    assert (await editor.delete(f"/api/v1/hosts/{plain_id}")).status_code == 204


async def test_admin_confirms_password_and_code_before_changing_scripts(
    settings: Settings, engine: AsyncEngine, api: Api
) -> None:
    async with _signed_in(settings, engine, api, UserRole.ADMIN) as (client, email, secret):
        host = _host()

        async def attempts() -> list[httpx.Response]:
            return [
                await _upload(client, "it-rights-bevestig", replace=True),
                await client.put(f"/api/v1/themaset/hosts/{host}", json={"extra_js": ["it-x"]}),
                await client.post("/api/v1/hosts", json={"hostname": host, "scripts": ["a-b"]}),
            ]

        for response in await attempts():
            assert response.status_code == 403, response.text
            assert response.json()["code"] == "confirmation_required"
        # Alleen CSS vraagt niets.
        css = await client.post("/api/v1/hosts", json={"hostname": _host(), "styles": ["a"]})
        assert css.status_code == 201, css.text

        for body in ({"password": "fout", "code": "000000"}, {"password": PASSWORD}):
            wrong = await client.post("/api/v1/auth/confirm", json=body)
            assert wrong.status_code == 422 and "set-cookie" not in wrong.headers
        code = await _fresh_code(engine, email, secret)
        ok = await client.post("/api/v1/auth/confirm", json={"password": PASSWORD, "code": code})
        assert ok.status_code == 200, ok.text
        assert ok.json() == {"expires_in": 600}
        for response in await attempts():
            assert response.status_code in (200, 201), response.text

        # De bevestiging hoort bij deze sessieversie en verdwijnt bij afmelden.
        kept = client.cookies.get("cssthema_bevestigd")
        assert kept
        await client.post("/api/v1/auth/logout-everywhere")
        assert client.cookies.get("cssthema_bevestigd") is None
        await _local_login(client, engine, email, secret)
        client.cookies.set("cssthema_bevestigd", kept, domain="test.local", path="/api/v1")
        again = await _upload(client, "it-rights-bevestig", replace=True)
        assert again.json()["code"] == "confirmation_required"
