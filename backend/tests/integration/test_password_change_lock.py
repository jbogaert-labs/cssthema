"""A wrong current password on "change password" counts towards the account lock.

Without this, a stolen session cookie allows unlimited guessing of the password.
"""

import uuid
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from cssthema.config import Settings
from cssthema.db.models.enums import UserRole
from cssthema.db.models.user import User
from cssthema.main import create_app
from cssthema.services import accounts

NEW_PASSWORD = "Een-nieuw-wachtwoord-7"  # gitleaks:allow (test value)


@pytest.fixture
async def client(settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings.model_copy(update={"auth_mode": "lokaal"}))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        yield client


async def test_wrong_current_password_locks_the_account(
    client: AsyncClient, engine: AsyncEngine
) -> None:
    email = f"it-{uuid.uuid4().hex[:8]}@example.be"
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user, temp = await accounts.create_local(
            session, email, role=UserRole.EDITOR, display_name=None, hours=24
        )
        await session.commit()
        user_id = user.id
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": temp})
    assert login.status_code == 200, login.text

    new_password = NEW_PASSWORD
    for _ in range(accounts.MAX_FAILED):
        wrong = await client.post(
            "/api/v1/auth/password",
            json={"current_password": "fout-" + "x" * 12, "new_password": new_password},
        )
        assert wrong.status_code == 422

    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        stored = await session.get(User, user_id)
        assert stored is not None
        assert stored.locked_until is not None

    # Locked: even the right current password is refused until the lock expires.
    locked = await client.post(
        "/api/v1/auth/password",
        json={"current_password": temp, "new_password": new_password},
    )
    assert locked.status_code == 422
    assert "probeer later" in locked.text or "try again later" in locked.text


async def test_success_resets_the_failure_counter(client: AsyncClient, engine: AsyncEngine) -> None:
    email = f"it-{uuid.uuid4().hex[:8]}@example.be"
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user, temp = await accounts.create_local(
            session, email, role=UserRole.EDITOR, display_name=None, hours=24
        )
        await session.commit()
        user_id = user.id
    await client.post("/api/v1/auth/login", json={"email": email, "password": temp})
    wrong = await client.post(
        "/api/v1/auth/password",
        json={"current_password": "fout-" + "x" * 12, "new_password": NEW_PASSWORD},
    )
    assert wrong.status_code == 422
    ok = await client.post(
        "/api/v1/auth/password",
        json={"current_password": temp, "new_password": NEW_PASSWORD},
    )
    assert ok.status_code == 200, ok.text
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        stored = await session.get(User, user_id)
        assert stored is not None
        assert stored.failed_logins == 0
