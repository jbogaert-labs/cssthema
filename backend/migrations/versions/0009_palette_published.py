"""palettes.published: wat de gedeelde themaset toont, apart van het concept (22/12)

Bestaande paletten stonden al in de themaset: die blijven er zoals ze nu zijn.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-22 14:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "palettes",
        sa.Column("published", postgresql.JSONB(none_as_null=True), nullable=True),
    )
    op.execute("UPDATE palettes SET published = jsonb_build_object('name', name, 'tokens', tokens)")


def downgrade() -> None:
    op.drop_column("palettes", "published")
