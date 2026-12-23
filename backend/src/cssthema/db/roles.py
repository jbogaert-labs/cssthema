"""Rechten voor een aparte app-rol (MIGRATION_DATABASE_URL).

Draaien de migraties met de eigenaar en de app met een eigen rol, dan krijgt die rol na elke
migratie (idempotent) lezen en schrijven op de tabellen, maar op `audit_logs` alleen lezen en
toevoegen; oude rijen wissen gaat via `cssthema_prune_audit` (migratie 0012).
"""

from sqlalchemy import Connection, text

APPEND_ONLY = ("audit_logs",)


def grant_app_role(connection: Connection, role: str) -> None:
    owner = connection.execute(text("SELECT current_user")).scalar_one()
    if role == owner:
        return
    quoted = connection.execute(text("SELECT quote_ident(:r)"), {"r": role}).scalar_one()
    for statement in (
        f"GRANT USAGE ON SCHEMA public TO {quoted}",
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {quoted}",
        f"GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {quoted}",
        *(f"REVOKE UPDATE, DELETE, TRUNCATE ON {t} FROM {quoted}" for t in APPEND_ONLY),
        f"GRANT EXECUTE ON FUNCTION cssthema_prune_audit(timestamptz) TO {quoted}",
    ):
        connection.execute(text(statement))
