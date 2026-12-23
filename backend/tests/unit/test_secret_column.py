"""Encrypted columns: values from before the encryption stay readable, a wrong key is an error."""

import pytest

from cssthema.db.models import _secret

PURPOSE = b"cssthema:test"


def test_seal_round_trip_and_legacy_plaintext() -> None:
    sealed = _secret.seal(PURPOSE, "JBSWY3DPEHPK3PXP")
    assert sealed.startswith(_secret.PREFIX) and "JBSWY3DPEHPK3PXP" not in sealed
    assert _secret.unseal(PURPOSE, sealed) == "JBSWY3DPEHPK3PXP"
    assert _secret.seal(PURPOSE, "x") != _secret.seal(PURPOSE, "x")  # fresh nonce
    assert _secret.unseal(PURPOSE, "JBSWY3DPEHPK3PXP") == "JBSWY3DPEHPK3PXP"


def test_other_purpose_or_damage_is_unreadable() -> None:
    sealed = _secret.seal(PURPOSE, "geheim")
    with pytest.raises(_secret.SecretUnreadableError):
        _secret.unseal(b"cssthema:other", sealed)
    with pytest.raises(_secret.SecretUnreadableError):
        _secret.unseal(PURPOSE, sealed[:-4] + "AAAA")


def test_unreadable_value_never_means_no_mfa() -> None:
    from cssthema.domain.auth import totp

    column = _secret.EncryptedString("cssthema:test")
    damaged = _secret.seal(PURPOSE, "JBSWY3DPEHPK3PXP")[:-4] + "AAAA"
    value = column.process_result_value(damaged, None)  # type: ignore[arg-type]
    assert value == _secret.UNREADABLE
    assert totp.verify(value, totp.code_at("JBSWY3DPEHPK3PXP"), last_step=None) is None
