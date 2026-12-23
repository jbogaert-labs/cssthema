"""themes, theme_versions: de hash van 0014 voor bestaande rijen

Een eigen migratie, en dus een eigen transactie: 0014 heeft de tabellen even helemaal nodig, dit
vullen kan bij duizenden versies langer duren en houdt lezen en publiceren niet tegen. De thema's
komen als laatste, want een draft bewaren wacht zolang zijn rij hier op slot staat.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-23 13:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Een database die de eerste vorm van 0014 al kreeg (nooit uitgebracht), heeft berekende kolommen:
# die zijn al gevuld. Versies zijn onveranderlijk, behalve voor de eigenaar die erom vraagt (0012).
FILL = """
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_attribute
        WHERE attrelid = 'theme_versions'::regclass AND attname = 'source_md5'
          AND attgenerated <> ''
    ) THEN
        RETURN;
    END IF;
    EXECUTE format('SET LOCAL ROLE %I', (
        SELECT pg_get_userbyid(relowner) FROM pg_class WHERE oid = 'theme_versions'::regclass
    ));
    PERFORM set_config('cssthema.allow_mutation', 'on', true);
    UPDATE theme_versions SET source_md5 = md5(css_source) WHERE source_md5 IS NULL;
    PERFORM set_config('cssthema.allow_mutation', 'off', true);
    UPDATE themes SET draft_md5 = md5(draft_css) WHERE draft_md5 IS NULL;
    RESET ROLE;
END;
$$
"""


def upgrade() -> None:
    op.execute(FILL)


def downgrade() -> None:
    pass  # 0014 removes the columns
