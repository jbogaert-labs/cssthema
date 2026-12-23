"""themes, theme_versions: hash van de CSS, om een gewijzigde draft snel te herkennen

De themalijst en het dashboard vergelijken elke draft met de live versie. Zonder hash leest de
database daarvoor alle CSS van alle thema's; met een hash alleen de rij. Triggers houden de
kolommen bij, dus een api van de vorige release hoeft ze niet te kennen.

Geen berekende kolom (GENERATED): die toevoegen herschrijft de hele tabel, en al die tijd wacht
elke request op een thema. Een lege kolom kost niets; 0015 vult ze voor bestaande rijen.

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

# tabel, kolom, bron, wanneer
COLUMNS = (
    ("themes", "draft_md5", "draft_css", "INSERT OR UPDATE OF draft_css"),
    ("theme_versions", "source_md5", "css_source", "INSERT"),  # versions never change
)


def upgrade() -> None:
    for table, column, source, events in COLUMNS:
        op.add_column(table, sa.Column(column, sa.String(32)))
        op.execute(
            f"""
            CREATE FUNCTION cssthema_{table}_md5() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                NEW.{column} := md5(NEW.{source});
                RETURN NEW;
            END;
            $$
            """
        )
        op.execute(
            f"CREATE TRIGGER {table}_md5 BEFORE {events} ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION cssthema_{table}_md5()"
        )


def downgrade() -> None:
    for table, column, _source, _events in COLUMNS:
        op.execute(f"DROP TRIGGER IF EXISTS {table}_md5 ON {table}")
        op.execute(f"DROP FUNCTION IF EXISTS cssthema_{table}_md5()")
        op.drop_column(table, column)
