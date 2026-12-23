"""themes, theme_versions: hash van de CSS, om een gewijzigde draft snel te herkennen

De themalijst en het dashboard vergelijken elke draft met de live versie. Zonder hash leest de
database daarvoor alle CSS van alle thema's; met een hash alleen de rij. De database houdt de
kolommen zelf bij, dus een api van de vorige release hoeft ze niet te kennen.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-23 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = (("themes", "draft_md5", "draft_css"), ("theme_versions", "source_md5", "css_source"))


def upgrade() -> None:
    for table, column, source in COLUMNS:
        op.add_column(
            table,
            sa.Column(column, sa.String(32), sa.Computed(f"md5({source})", persisted=True)),
        )


def downgrade() -> None:
    for table, column, _source in COLUMNS:
        op.drop_column(table, column)
