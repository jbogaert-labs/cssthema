"""Blokkering na 10 fouten (CT-07): niet te verlengen, en geen buitensluiten van de eigenaar."""

from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from cssthema.services import accounts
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
