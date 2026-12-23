"""Indexes die gebruikt worden, en geen andere

- Vreemde sleutels die bij het verwijderen van een thema, versie of bestand gecontroleerd worden
  krijgen een index, net als de API-key in het audit-log (filter op wie het deed).
- Indexen die geen enkele query gebruikt, verdwijnen.
- `snapshot_selectors` wordt leeggemaakt: de api leest die tabel nooit en vult ze niet meer. De
  tabel zelf blijft nog één release bestaan, want een node die nog op 0.14 draait schrijft erin.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-23 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW = (
    ("ix_theme_versions_source_version_id", "theme_versions", "source_version_id"),
    ("ix_themes_published_version_id", "themes", "published_version_id"),
    ("ix_dom_snapshots_document_asset_id", "dom_snapshots", "document_asset_id"),
    ("ix_services_favicon_asset_id", "services", "favicon_asset_id"),
    ("ix_audit_logs_actor_api_key_id", "audit_logs", "actor_api_key_id"),
)


def upgrade() -> None:
    for name, table, column in NEW:
        op.create_index(name, table, [column], postgresql_where=sa.text(f"{column} IS NOT NULL"))
    op.drop_index("ix_jobs_status_created", table_name="jobs")
    op.drop_index("ix_jobs_created_by", table_name="jobs")
    op.drop_index("ix_services_tags", table_name="services")
    op.drop_index("ix_snapshot_selectors_name_trgm", table_name="snapshot_selectors")
    op.execute("TRUNCATE snapshot_selectors")


def downgrade() -> None:
    op.create_index(
        "ix_snapshot_selectors_name_trgm",
        "snapshot_selectors",
        ["name"],
        postgresql_using="gin",
        postgresql_ops={"name": "gin_trgm_ops"},
    )
    op.create_index("ix_services_tags", "services", ["tags"], postgresql_using="gin")
    op.create_index("ix_jobs_created_by", "jobs", ["created_by", "created_at"])
    op.create_index("ix_jobs_status_created", "jobs", ["status", "created_at"])
    for name, table, _ in reversed(NEW):
        op.drop_index(name, table_name=table)
