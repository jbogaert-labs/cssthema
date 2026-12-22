"""appearance_images: logo en achtergrond van het dashboard zelf (22/12)

Leeg bij het starten: zonder keuze ziet LookForge eruit zoals voorheen.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-22 21:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "appearance_images",
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("mime", sa.String(length=20), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind IN ('logo', 'achtergrond')",
            name=op.f("ck_appearance_images_appearance_images_kind"),
        ),
        sa.CheckConstraint(
            "mime IN ('image/png', 'image/jpeg', 'image/webp')",
            name=op.f("ck_appearance_images_appearance_images_mime"),
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"], ["users.id"], name=op.f("fk_appearance_images_updated_by_users")
        ),
        sa.PrimaryKeyConstraint("kind", name=op.f("pk_appearance_images")),
    )


def downgrade() -> None:
    op.drop_table("appearance_images")
