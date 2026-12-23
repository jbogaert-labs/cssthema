"""users: plaats voor versleutelde TOTP-geheimen

Alleen bredere kolommen. Bestaande geheimen versleutelt de worker 's nachts (`encrypt_secrets`):
tijdens een update per node leest een api van de vorige release ze nog, en die kent alleen
gewone tekst.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-23 00:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from cssthema.db.models._secret import PREFIX, UNREADABLE, SecretUnreadableError, unseal

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("totp_secret", "totp_pending_secret")


def upgrade() -> None:
    for column in COLUMNS:
        op.alter_column("users", column, type_=sa.String(length=255), existing_nullable=True)


def _decrypt() -> None:
    if op.get_context().as_sql:
        raise NotImplementedError(
            "downgrading 0011 decrypts secrets and cannot be written as SQL; "
            "run `alembic downgrade 0010` against the database"
        )
    bind = op.get_bind()
    for column in COLUMNS:
        purpose = f"cssthema:users.{column}".encode()
        users = sa.table("users", sa.column("id"), sa.column(column))
        field = users.c[column]
        rows = bind.execute(sa.select(users.c.id, field).where(field.startswith(PREFIX))).all()
        for user_id, value in rows:
            try:
                new = unseal(purpose, value)
            except SecretUnreadableError:
                # Another key: no code matched it anyway. Never NULL (that would be "no MFA").
                new = UNREADABLE
            bind.execute(sa.update(users).where(users.c.id == user_id).values({column: new}))


def downgrade() -> None:
    _decrypt()
    for column in COLUMNS:
        op.alter_column("users", column, type_=sa.String(length=64), existing_nullable=True)
