"""users: TOTP-geheimen versleuteld opslaan

De kolommen worden breder en bestaande geheimen worden versleuteld met dezelfde sleutel als de
andere opgeslagen geheimen (ENCRYPTION_KEY, anders SECRET_KEY).

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-23 00:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from cssthema.db.models._secret import PREFIX, UNREADABLE, SecretUnreadableError, seal, unseal

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("totp_secret", "totp_pending_secret")


def _convert(encrypt: bool) -> None:
    bind = op.get_bind()
    for column in COLUMNS:
        purpose = f"cssthema:users.{column}".encode()
        rows = bind.execute(
            sa.text(f"SELECT id, {column} FROM users WHERE {column} IS NOT NULL")  # noqa: S608
        ).all()
        for user_id, value in rows:
            if encrypt == value.startswith(PREFIX):
                continue
            if encrypt:
                new = seal(purpose, value)
            else:
                try:
                    new = unseal(purpose, value)
                except SecretUnreadableError:
                    # Another key: no code matched it anyway. Never NULL (that would be "no MFA").
                    new = UNREADABLE
            bind.execute(
                sa.text(f"UPDATE users SET {column} = :value WHERE id = :id"),  # noqa: S608
                {"value": new, "id": user_id},
            )


def upgrade() -> None:
    for column in COLUMNS:
        op.alter_column("users", column, type_=sa.String(length=255), existing_nullable=True)
    _convert(encrypt=True)


def downgrade() -> None:
    _convert(encrypt=False)
    for column in COLUMNS:
        op.alter_column("users", column, type_=sa.String(length=64), existing_nullable=True)
