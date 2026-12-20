"""Revoked session cookies: a Redis outage must never block signing in."""

import time

from cssthema.services import session_revocation


class _BrokenRedis:
    async def set(self, *args: object, **kwargs: object) -> None:
        raise ConnectionError("redis down")

    async def exists(self, *args: object) -> int:
        raise ConnectionError("redis down")


async def test_redis_outage_fails_open() -> None:
    broken = _BrokenRedis()
    await session_revocation.revoke(broken, "token", int(time.time()) + 60)  # type: ignore[arg-type]
    assert await session_revocation.is_revoked(broken, "token") is False  # type: ignore[arg-type]


async def test_without_redis_nothing_is_revoked() -> None:
    await session_revocation.revoke(None, "token", int(time.time()) + 60)
    assert await session_revocation.is_revoked(None, "token") is False
