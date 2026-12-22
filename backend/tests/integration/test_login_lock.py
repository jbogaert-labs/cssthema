"""Blokkering na 10 fouten: niet te verlengen, en geen buitensluiten van de eigenaar."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from cssthema.config import Settings
from cssthema.db.models import AuditLog
from cssthema.db.models.user import User
from cssthema.main import create_app
from cssthema.services import accounts, ntfy
from tests.integration.test_oidc import PASSWORD, _fresh_code, _ready_local


async def _try(engine: AsyncEngine, email: str, password: str, code: str | None) -> bool:
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        try:
            await accounts.authenticate(session, email, password, code, ip="192.0.2.7")
        except accounts.LoginFailedError:
            return False
        return True


async def _lock(engine: AsyncEngine, email: str) -> datetime:
    for _ in range(accounts.MAX_FAILED):
        assert not await _try(engine, email, "fout-wachtwoord", None)
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user = await accounts.find_local(session, email)
        assert user is not None and user.locked_until is not None
        assert user.locked_until > datetime.now(UTC)
        return user.locked_until


async def test_failures_during_a_lock_do_not_extend_it(engine: AsyncEngine) -> None:
    email, _ = await _ready_local(engine, mfa=True)
    until = await _lock(engine, email)
    for _ in range(accounts.MAX_FAILED + 2):
        assert not await _try(engine, email, "fout-wachtwoord", None)
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user = await accounts.find_local(session, email)
        assert user is not None
        assert user.locked_until == until
        assert user.failed_logins == 0


async def test_owner_with_password_and_code_gets_in_during_a_lock(engine: AsyncEngine) -> None:
    email, secret = await _ready_local(engine, mfa=True)
    await _lock(engine, email)
    # Alleen het wachtwoord: dezelfde fout als een fout wachtwoord (verraadt niets).
    assert not await _try(engine, email, PASSWORD, None)
    assert not await _try(engine, email, PASSWORD, "000000")
    assert await _try(engine, email, PASSWORD, await _fresh_code(engine, email, secret))
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user = await accounts.find_local(session, email)
        assert user is not None and user.locked_until is None


async def test_account_without_mfa_stays_locked(engine: AsyncEngine) -> None:
    email, _ = await _ready_local(engine, mfa=False)
    await _lock(engine, email)
    assert not await _try(engine, email, PASSWORD, None)


@pytest.mark.parametrize("code", ["", "   "])
async def test_empty_code_during_lock_is_refused(engine: AsyncEngine, code: str) -> None:
    email, _ = await _ready_local(engine, mfa=True)
    await _lock(engine, email)
    assert not await _try(engine, email, PASSWORD, code)


async def _user(engine: AsyncEngine, email: str) -> User:
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user = await accounts.find_local(session, email)
        assert user is not None
        return user


async def _denied_codes(engine: AsyncEngine, email: str) -> int:
    user = await _user(engine, email)
    async with async_sessionmaker(engine)() as session:
        found = await session.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(
                AuditLog.entity_id == user.id,
                AuditLog.action == "account.login_denied",
                AuditLog.changes["reden"].astext == "mfa-code",
            )
        )
        return int(found or 0)


async def test_wrong_codes_during_a_lock_are_limited_and_logged(engine: AsyncEngine) -> None:
    email, secret = await _ready_local(engine, mfa=True)
    until = await _lock(engine, email)
    for _ in range(accounts.MAX_LOCKED_CODES):
        assert not await _try(engine, email, PASSWORD, "000000")
    # De pogingen zijn op: ook de juiste code komt er nu niet meer in.
    code = await _fresh_code(engine, email, secret)
    assert not await _try(engine, email, PASSWORD, code)
    assert await _denied_codes(engine, email) == accounts.MAX_LOCKED_CODES + 1
    user = await _user(engine, email)
    assert user.locked_until == until
    assert user.failed_logins == accounts.MAX_LOCKED_CODES


async def test_right_code_within_the_limit_still_gets_in(engine: AsyncEngine) -> None:
    email, secret = await _ready_local(engine, mfa=True)
    await _lock(engine, email)
    for _ in range(accounts.MAX_LOCKED_CODES - 1):
        assert not await _try(engine, email, PASSWORD, "000000")
    assert await _try(engine, email, PASSWORD, await _fresh_code(engine, email, secret))
    user = await _user(engine, email)
    assert user.locked_until is None and user.failed_logins == 0


async def test_parallel_wrong_codes_each_count(engine: AsyncEngine) -> None:
    email, _ = await _ready_local(engine, mfa=True)
    await _lock(engine, email)
    tries = [_try(engine, email, PASSWORD, "000000") for _ in range(accounts.MAX_LOCKED_CODES)]
    assert not any(await asyncio.gather(*tries))
    assert (await _user(engine, email)).failed_logins == accounts.MAX_LOCKED_CODES


async def test_code_attempts_do_not_carry_over_after_the_lock(engine: AsyncEngine) -> None:
    email, secret = await _ready_local(engine, mfa=True)
    await _lock(engine, email)
    for _ in range(accounts.MAX_LOCKED_CODES):
        assert not await _try(engine, email, PASSWORD, "000000")
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        user = await accounts.find_local(session, email)
        assert user is not None
        user.locked_until = datetime.now(UTC) - timedelta(seconds=1)
        await session.commit()
    assert not await _try(engine, email, PASSWORD, "000000")
    user = await _user(engine, email)
    assert user.locked_until is None and user.failed_logins == 1
    assert await _try(engine, email, PASSWORD, await _fresh_code(engine, email, secret))


async def test_wrong_code_with_the_right_password_is_reported(
    settings: Settings, engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    reported: list[dict[str, ntfy.Problem]] = []
    monkeypatch.setattr(
        ntfy, "report_later", lambda _maker, _settings, *, problems: reported.append(problems)
    )
    email, _ = await _ready_local(engine, mfa=True)
    app = create_app(settings.model_copy(update={"auth_mode": "lokaal"}))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):

        async def login(password: str, code: str) -> dict[str, object]:
            response = await client.post(
                "/api/v1/auth/login", json={"email": email, "password": password, "code": code}
            )
            assert response.status_code == 401
            return {k: v for k, v in response.json().items() if k != "request_id"}

        wrong_password = await login("fout-wachtwoord", "000000")
        assert reported == []
        # Hetzelfde antwoord: het verraadt niet dat het wachtwoord klopte.
        assert await login(PASSWORD, "000000") == wrong_password
        assert len(reported) == 1
        await _lock(engine, email)
        assert await login(PASSWORD, "000000") == wrong_password
        assert len(reported) == 2
    (problem,) = reported[0].values()
    assert email in problem.body
