"""Kolomtype dat een geheim versleuteld opslaat (AES-GCM, sleutel uit ENCRYPTION_KEY/SECRET_KEY).

Zelfde sleutelbron als het OIDC-clientsecret en het ntfy-token: `ENCRYPTION_KEY`, of anders
`SECRET_KEY`. Een waarde zonder het voorvoegsel is van vóór de versleuteling en wordt zoals hij
is gelezen; `encrypt_plain_totp_secrets` zet die bij de start om.
"""

import base64
import os
from typing import Any

import structlog
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import String
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

PREFIX = "enc1:"
# Wat een onleesbaar geheim oplevert: nooit None (dat zou "geen MFA" betekenen), maar een
# waarde waarmee geen enkele code klopt. `cssthema-account reset <e-mail>` lost het op.
UNREADABLE = "!onleesbaar"


class SecretUnreadableError(Exception):
    """Het opgeslagen geheim is niet te ontsleutelen (andere ENCRYPTION_KEY/SECRET_KEY)."""


def _cipher(purpose: bytes) -> AESGCM:
    from cssthema.config import get_settings

    settings = get_settings()
    material = (
        settings.encryption_key.get_secret_value()
        if settings.encryption_key and settings.encryption_key.get_secret_value()
        else settings.secret_key.get_secret_value()
    )
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"cssthema-columns", info=purpose).derive(
        material.encode()
    )
    return AESGCM(key)


def seal(purpose: bytes, plain: str) -> str:
    nonce = os.urandom(12)
    blob = nonce + _cipher(purpose).encrypt(nonce, plain.encode(), purpose)
    return PREFIX + base64.urlsafe_b64encode(blob).decode()


def unseal(purpose: bytes, stored: str) -> str:
    if not stored.startswith(PREFIX):
        return stored  # van vóór de versleuteling
    try:
        blob = base64.urlsafe_b64decode(stored[len(PREFIX) :])
        return _cipher(purpose).decrypt(blob[:12], blob[12:], purpose).decode()
    except (InvalidTag, ValueError, UnicodeDecodeError) as exc:
        raise SecretUnreadableError("sleutel klopt niet") from exc


class EncryptedString(TypeDecorator[str]):
    """Tekst die versleuteld in de database staat en leesbaar in Python."""

    impl = String(255)
    cache_ok = True

    def __init__(self, purpose: str) -> None:
        super().__init__()
        self.purpose = purpose.encode()

    def process_bind_param(self, value: str | None, dialect: Dialect) -> str | None:
        if value is None or value.startswith(PREFIX):
            return value
        return seal(self.purpose, value)

    def process_result_value(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        try:
            return unseal(self.purpose, value)
        except SecretUnreadableError:
            structlog.get_logger(__name__).error(
                "secret_unreadable",
                column=self.purpose.decode(),
                detail="key changed; run cssthema-account reset for the account",
            )
            return UNREADABLE
