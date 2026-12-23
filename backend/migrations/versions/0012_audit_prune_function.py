"""audit_logs: wissen alleen nog via een functie van de eigenaar

Tot nu kon elke databaserol die `cssthema.allow_mutation` zette audit-rijen wijzigen of wissen.
Nu geldt die uitzondering alleen nog voor de eigenaar van de tabel, en wist de app oude rijen
via `cssthema_prune_audit`, die van de eigenaar is (SECURITY DEFINER) en nooit rijen van de
laatste 7 dagen raakt. Draait de app met een eigen rol (MIGRATION_DATABASE_URL, zie de
beveiligingsdocumentatie), dan kan die het logboek dus niet meer aanpassen. Met één rol, zoals
tot nu, verandert er niets aan wat werkt.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-23 01:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FORBID_OWNER_ONLY = """
CREATE OR REPLACE FUNCTION cssthema_forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF current_setting('cssthema.allow_mutation', true) = 'on'
       AND current_user = (SELECT pg_get_userbyid(relowner) FROM pg_class WHERE oid = TG_RELID)
    THEN
        RETURN COALESCE(NEW, OLD);
    END IF;
    RAISE EXCEPTION '% on % is not allowed (immutable table)', TG_OP, TG_TABLE_NAME
        USING ERRCODE = 'insufficient_privilege';
END;
$$
"""

FORBID_ORIGINAL = """
CREATE OR REPLACE FUNCTION cssthema_forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF current_setting('cssthema.allow_mutation', true) = 'on' THEN
        RETURN COALESCE(NEW, OLD);
    END IF;
    RAISE EXCEPTION '% on % is not allowed (immutable table)', TG_OP, TG_TABLE_NAME
        USING ERRCODE = 'insufficient_privilege';
END;
$$
"""

PRUNE = """
CREATE OR REPLACE FUNCTION cssthema_prune_audit(cutoff timestamptz) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE
    removed bigint;
BEGIN
    IF cutoff IS NULL OR cutoff > now() - interval '7 days' THEN
        RAISE EXCEPTION 'audit rows of the last 7 days are always kept'
            USING ERRCODE = 'insufficient_privilege';
    END IF;
    PERFORM set_config('cssthema.allow_mutation', 'on', true);
    DELETE FROM audit_logs WHERE at < cutoff;
    GET DIAGNOSTICS removed = ROW_COUNT;
    PERFORM set_config('cssthema.allow_mutation', 'off', true);
    RETURN removed;
END;
$$
"""

# Rechten voor een aparte app-rol (MIGRATION_DATABASE_URL), door de eigenaar aangeroepen na de
# migraties (`cssthema.db.roles`). De rolnaam komt als parameter binnen en wordt met %I gequote.
GRANT_APP_ROLE = """
CREATE OR REPLACE FUNCTION cssthema_grant_app_role(app_role text) RETURNS void
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    IF app_role IS NULL OR app_role = current_user THEN
        RETURN;
    END IF;
    EXECUTE format('GRANT USAGE ON SCHEMA public TO %I', app_role);
    EXECUTE format(
        'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO %I', app_role);
    EXECUTE format(
        'GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO %I', app_role);
    EXECUTE format('REVOKE UPDATE, DELETE, TRUNCATE ON audit_logs FROM %I', app_role);
    EXECUTE format(
        'GRANT EXECUTE ON FUNCTION cssthema_prune_audit(timestamptz) TO %I', app_role);
    EXECUTE format(
        'REVOKE EXECUTE ON FUNCTION cssthema_grant_app_role(text) FROM PUBLIC, %I', app_role);
END;
$$
"""


def upgrade() -> None:
    op.execute(FORBID_OWNER_ONLY)
    op.execute(PRUNE)
    op.execute(GRANT_APP_ROLE)


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS cssthema_grant_app_role(text)")
    op.execute("DROP FUNCTION IF EXISTS cssthema_prune_audit(timestamptz)")
    op.execute(FORBID_ORIGINAL)
