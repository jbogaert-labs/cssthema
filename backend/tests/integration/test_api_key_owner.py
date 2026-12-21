"""Een key geldt alleen zolang zijn eigenaar zich zelf kan aanmelden.

Met AUTH_MODE=geen is elke request het ingebouwde account (local:beheerder); zijn keys
mogen niet geldig blijven nadat de login aangezet is. Een key van een echt lokaal account
blijft wel werken.
"""

import uuid
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from cssthema.config import Settings
from cssthema.db.models import ApiKey
from cssthema.db.models.enums import UserRole
from cssthema.domain.auth import api_keys
from cssthema.main import create_app
from cssthema.services import accounts
from tests.integration.api_helpers import Api


@pytest.fixture
async def login_client(settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings.model_copy(update={"auth_mode": "lokaal"}))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        yield client


async def test_key_from_open_mode_stops_working_once_login_is_on(
    api: Api, login_client: AsyncClient
) -> None:
    created = await api.client.post(
        "/api/v1/api-keys", json={"name": "it-open-mode", "scopes": ["themes:read"]}
    )
    assert created.status_code == 201, created.text
    headers = {"Authorization": f"Bearer {created.json()['secret']}"}
    try:
        # Zonder login werkt hij nog (de modus waarin hij gemaakt is).
        assert (await api.client.get("/api/v1/themes", headers=headers)).status_code == 200
        refused = await login_client.get("/api/v1/themes", headers=headers)
        assert refused.status_code == 401
        assert refused.json()["code"] == "invalid_api_key"
    finally:
        await api.client.delete(f"/api/v1/api-keys/{created.json()['id']}")


async def test_key_of_a_local_account_keeps_working(
    engine: AsyncEngine, login_client: AsyncClient
) -> None:
    email = f"it-{uuid.uuid4().hex[:8]}@example.be"
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user, _ = await accounts.create_local(
            session, email, role=UserRole.EDITOR, display_name=None, hours=24
        )
        user.must_change_password = False
        user.totp_secret = "JBSWY3DPEHPK3PXP"
        await session.commit()
        new = api_keys.generate()
        session.add(
            ApiKey(
                id=uuid.uuid4(),
                user_id=user.id,
                name="it-local",
                prefix=new.prefix,
                secret_hash=new.secret_hash,
                scopes=["themes:read"],
            )
        )
        await session.commit()
    response = await login_client.get(
        "/api/v1/themes", headers={"Authorization": f"Bearer {new.token}"}
    )
    assert response.status_code == 200, response.text
