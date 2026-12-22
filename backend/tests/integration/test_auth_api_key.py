"""An API key opens nothing on the /auth router: signing in is for a person."""

import uuid
from collections.abc import AsyncIterator

import pytest
from fastapi.routing import APIRoute
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from cssthema.api.v1 import auth
from cssthema.config import Settings
from cssthema.db.models.enums import ApiKeyScope
from cssthema.db.models.user import User
from cssthema.domain.auth import session_token
from cssthema.main import create_app
from cssthema.services import accounts
from tests.integration.test_oidc import PASSWORD, _fresh_code, _ready_local

ROUTES = sorted(
    (method, route.path)
    for route in auth.router.routes
    if isinstance(route, APIRoute)
    for method in route.methods
)


@pytest.fixture
async def client(settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings.model_copy(update={"auth_mode": "lokaal"}))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        yield client


async def _key_of_ready_account(client: AsyncClient, engine: AsyncEngine) -> tuple[str, str]:
    email, secret = await _ready_local(engine, mfa=True)
    code = await _fresh_code(engine, email, secret)
    login = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD, "code": code}
    )
    assert login.status_code == 200, login.text
    created = await client.post(
        "/api/v1/api-keys",
        json={"name": f"it-{uuid.uuid4().hex[:6]}", "scopes": [s.value for s in ApiKeyScope]},
    )
    assert created.status_code == 201, created.text
    client.cookies.clear()
    return email, created.json()["secret"]


async def _user(engine: AsyncEngine, email: str) -> User:
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user = await accounts.find_local(session, email)
        assert user is not None
        return user


async def test_every_auth_route_refuses_a_key(client: AsyncClient, engine: AsyncEngine) -> None:
    assert len(ROUTES) >= 14
    email, key = await _key_of_ready_account(client, engine)
    before = await _user(engine, email)
    body = {
        "email": email,
        "password": PASSWORD,
        "current_password": PASSWORD,
        "new_password": "Een-ander-wachtwoord-8",  # gitleaks:allow (test value)
        "code": "000000",
    }
    for scheme in ("Bearer", "bearer"):
        for method, path in ROUTES:
            response = await client.request(
                method,
                f"/api/v1{path}",
                json=body if method != "GET" else None,
                headers={"Authorization": f"{scheme} {key}"},
            )
            assert response.status_code == 403, (method, path, response.text)
            assert response.json()["code"] == "session_required", path
            assert "set-cookie" not in response.headers, path
    after = await _user(engine, email)
    assert after.password_hash == before.password_hash
    assert after.session_version == before.session_version
    assert after.failed_logins == before.failed_logins


async def test_key_next_to_a_session_cookie_is_refused_too(
    client: AsyncClient, engine: AsyncEngine, settings: Settings
) -> None:
    email, key = await _key_of_ready_account(client, engine)
    user = await _user(engine, email)
    cookie = session_token.issue(
        settings.secret_key.get_secret_value(), user.id, user.session_version, 60
    )
    client.cookies.set(session_token.COOKIE_NAME, cookie)
    assert (await client.get("/api/v1/auth/logins")).status_code == 200
    mixed = await client.post(
        "/api/v1/auth/logout-everywhere", headers={"Authorization": f"Bearer {key}"}
    )
    assert mixed.status_code == 403
    assert (await _user(engine, email)).session_version == user.session_version
