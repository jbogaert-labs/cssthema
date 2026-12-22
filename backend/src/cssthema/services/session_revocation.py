"""Afgemelde sessiecookies: na "Afmelden" werkt die ene cookie niet meer.

De cookie is ondertekend en heeft geen tabel (`domain/auth/session_token.py`); zonder deze
lijst bleef een gekopieerde cookie na afmelden geldig tot hij verliep. We bewaren alleen een
hash van de cookie in Redis, tot het moment waarop hij toch al zou verlopen.

Is Redis even weg, dan gaan aanmelden en de bestaande sessies gewoon door (lokaal aanmelden
moet altijd werken); dat wordt gelogd. Lukt het afmelden zelf niet in Redis, dan meldt de api
alle sessies van dat account af (sessieversie in de database, zoals "Overal afmelden"): een
afmelding houdt dus altijd stand. In Docker bewaart Redis zijn gegevens (appendonly), zodat een
herstart van Redis afgemelde cookies niet terug geldig maakt.
"""

import asyncio
import hashlib
import time

from redis.asyncio import Redis

from cssthema.logging import get_logger

KEY_PREFIX = "auth:sessie-uit:"
REDIS_TIMEOUT_S = 1.0

log = get_logger(__name__)


def _key(token: str) -> str:
    return KEY_PREFIX + hashlib.sha256(token.encode("utf-8")).hexdigest()


async def revoke(redis: Redis | None, token: str, expires_at: int) -> bool:
    """Deze cookie ongeldig maken tot `expires_at` (unix-tijd); False als dat niet lukte."""
    ttl = int(expires_at - time.time())
    if ttl <= 0:
        return True
    if redis is None:
        return False
    try:
        async with asyncio.timeout(REDIS_TIMEOUT_S):
            await redis.set(_key(token), b"1", ex=ttl)
    except Exception as exc:
        log.warning("session_revoke_failed", error=repr(exc))
        return False
    return True


async def is_revoked(redis: Redis | None, token: str) -> bool:
    if redis is None:
        return False
    try:
        async with asyncio.timeout(REDIS_TIMEOUT_S):
            return bool(await redis.exists(_key(token)))
    except Exception as exc:
        log.warning("session_revocation_check_failed", error=repr(exc))
        return False
