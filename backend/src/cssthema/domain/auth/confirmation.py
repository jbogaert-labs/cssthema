"""Bewijs dat iemand zonet opnieuw zijn wachtwoord en MFA-code gaf (of zich opnieuw bij
Authentik aanmeldde): een eigen cookie naast de sessie, 10 minuten geldig.

Nodig om te wijzigen welke scripts in apps draaien (services/script_rights.py). Het bewijs
hoort bij één account en één sessieversie: na "overal afmelden" of een nieuw wachtwoord telt
het niet meer. Ondertekend met SECRET_KEY (HMAC-SHA256), met een eigen doel, zodat geen ander
cookie ervoor kan doorgaan.
"""

import base64
import hashlib
import hmac
import time
import uuid

COOKIE_NAME = "cssthema_bevestigd"
TTL_SECONDS = 600
_PURPOSE = b"cssthema-bevestigd|"


def _sign(secret: str, payload: str) -> str:
    mac = hmac.new(secret.encode(), _PURPOSE + payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode("ascii").rstrip("=")


def issue(secret: str, user_id: uuid.UUID, version: int, now: float | None = None) -> str:
    expires = int((time.time() if now is None else now) + TTL_SECONDS)
    payload = f"{user_id.hex}.{version}.{expires}"
    return f"{payload}.{_sign(secret, payload)}"


def is_valid(
    secret: str, token: str | None, user_id: uuid.UUID, version: int, now: float | None = None
) -> bool:
    if not token or len(token) > 512:
        return False
    payload, _, signature = token.rpartition(".")
    if not hmac.compare_digest(_sign(secret, payload).encode(), signature.encode()):
        return False
    user_hex, token_version, expires = payload.split(".")
    return (user_hex, token_version) == (user_id.hex, str(version)) and int(expires) >= (
        time.time() if now is None else now
    )
