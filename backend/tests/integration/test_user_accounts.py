"""Accounts from the Users page: new user, one-time password and MFA reset (admin only)."""

import uuid
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from cssthema.config import Settings
from cssthema.db.models import AuditLog, User
from cssthema.db.models.enums import UserRole
from cssthema.domain.auth import passwords, totp
from cssthema.main import create_app
from cssthema.services import accounts

PASSWORD = "Een-goed-wachtwoord-42"  # gitleaks:allow (test value)


@pytest.fixture
async def client(settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings.model_copy(update={"auth_mode": "lokaal"}))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        yield client


async def _ready(engine: AsyncEngine, role: UserRole) -> tuple[str, str]:
    """A local account with its own password and MFA, ready to sign in."""
    email = f"acc-{uuid.uuid4().hex[:8]}@example.be"
    secret = totp.new_secret()
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user, _ = await accounts.create_local(
            session, email, role=role, display_name=None, hours=24
        )
        user.password_hash = passwords.hash_password(PASSWORD)
        user.must_change_password = False
        user.password_expires_at = None
        user.totp_secret = secret
        await session.commit()
    return email, secret


async def _login(client: AsyncClient, email: str, secret: str) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD, "code": totp.code_at(secret)},
    )
    assert response.status_code == 200, response.text


async def _user(engine: AsyncEngine, email: str) -> User:
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user = await accounts.find_local(session, email)
        assert user is not None
        return user


@pytest.mark.parametrize("role", [UserRole.EDITOR, UserRole.VIEWER])
async def test_only_an_admin_manages_accounts(
    client: AsyncClient, engine: AsyncEngine, role: UserRole
) -> None:
    other, _ = await _ready(engine, UserRole.VIEWER)
    other_id = (await _user(engine, other)).id
    email, secret = await _ready(engine, role)
    await _login(client, email, secret)
    for path in (
        "/api/v1/users",
        f"/api/v1/users/{other_id}/password",
        f"/api/v1/users/{other_id}/mfa-reset",
    ):
        body = {"email": f"x-{uuid.uuid4().hex[:6]}@example.be"} if path.endswith("users") else None
        response = await client.post(path, json=body)
        assert response.status_code == 403, (path, response.text)
        assert response.json()["code"] == "forbidden_role"
    after = await _user(engine, other)
    assert after.totp_secret is not None and not after.must_change_password


async def test_anonymous_cannot_manage_accounts(client: AsyncClient) -> None:
    response = await client.post("/api/v1/users", json={"email": "anon@example.be"})
    assert response.status_code == 401


async def test_admin_creates_an_account_with_a_one_time_password(
    client: AsyncClient, engine: AsyncEngine
) -> None:
    admin, secret = await _ready(engine, UserRole.ADMIN)
    await _login(client, admin, secret)
    email = f"New-{uuid.uuid4().hex[:8]}@Example.be"
    response = await client.post("/api/v1/users", json={"email": email})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["email"] == email.lower()
    assert body["user"]["role"] == "viewer"  # the default is the smallest role
    assert body["user"]["source"] == "lokaal" and body["user"]["mfa"] is False
    assert body["valid_hours"] == 24 and len(body["one_time_password"]) >= 12

    again = await client.post("/api/v1/users", json={"email": email.lower(), "role": "admin"})
    assert again.status_code == 409
    bad = await client.post("/api/v1/users", json={"email": "not an address"})
    assert bad.status_code == 422

    # The new account signs in with the one-time password and must choose its own.
    fresh = AsyncClient(transport=client._transport, base_url="http://test")
    async with fresh:
        login = await fresh.post(
            "/api/v1/auth/login", json={"email": email, "password": body["one_time_password"]}
        )
        assert login.status_code == 200, login.text
        assert login.json()["must_change_password"] is True

    async with async_sessionmaker(engine)() as session:
        actions = (
            await session.execute(
                select(AuditLog.action, AuditLog.actor_user_id).where(
                    AuditLog.entity_id == uuid.UUID(body["user"]["id"])
                )
            )
        ).all()
    admin_id = (await _user(engine, admin)).id
    assert ("account.create", admin_id) in actions


async def test_new_password_keeps_mfa_and_signs_out(
    client: AsyncClient, engine: AsyncEngine
) -> None:
    target, target_secret = await _ready(engine, UserRole.EDITOR)
    before = await _user(engine, target)
    admin, secret = await _ready(engine, UserRole.ADMIN)
    await _login(client, admin, secret)

    response = await client.post(f"/api/v1/users/{before.id}/password")
    assert response.status_code == 200, response.text
    temp = response.json()["one_time_password"]
    after = await _user(engine, target)
    assert after.totp_secret == target_secret  # MFA stays
    assert after.must_change_password is True
    assert after.session_version > before.session_version
    assert not passwords.verify_password(PASSWORD, after.password_hash)
    assert passwords.verify_password(temp, after.password_hash)


async def test_mfa_reset_keeps_the_password(client: AsyncClient, engine: AsyncEngine) -> None:
    target, _ = await _ready(engine, UserRole.EDITOR)
    before = await _user(engine, target)
    admin, secret = await _ready(engine, UserRole.ADMIN)
    await _login(client, admin, secret)

    response = await client.post(f"/api/v1/users/{before.id}/mfa-reset")
    assert response.status_code == 200, response.text
    assert response.json()["mfa"] is False
    after = await _user(engine, target)
    assert after.totp_secret is None
    assert after.password_hash == before.password_hash
    assert after.session_version > before.session_version


async def test_not_for_your_own_or_an_unknown_account(
    client: AsyncClient, engine: AsyncEngine
) -> None:
    admin, secret = await _ready(engine, UserRole.ADMIN)
    await _login(client, admin, secret)
    me = (await _user(engine, admin)).id
    for action in ("password", "mfa-reset"):
        own = await client.post(f"/api/v1/users/{me}/{action}")
        assert own.status_code == 409 and own.json()["code"] == "own_account"
        missing = await client.post(f"/api/v1/users/{uuid.uuid4()}/{action}")
        assert missing.status_code == 404
    mine = await _user(engine, admin)
    assert mine.totp_secret == secret and not mine.must_change_password


async def test_totp_secrets_are_stored_encrypted(client: AsyncClient, engine: AsyncEngine) -> None:
    """A database dump or backup holds no usable second factor; sign-in still works."""
    email, secret = await _ready(engine, UserRole.EDITOR)
    async with engine.connect() as conn:
        stored = (
            await conn.execute(
                text("SELECT totp_secret FROM users WHERE email = :email"), {"email": email}
            )
        ).scalar_one()
    assert stored.startswith("enc1:") and secret not in stored
    assert (await _user(engine, email)).totp_secret == secret
    await _login(client, email, secret)
