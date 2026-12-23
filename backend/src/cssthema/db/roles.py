"""Rechten voor een aparte app-rol (MIGRATION_DATABASE_URL).

Draaien de migraties met de eigenaar en de app met een eigen rol, dan krijgt die rol na elke
migratie (idempotent) lezen en schrijven op de tabellen, maar op `audit_logs` alleen lezen en
toevoegen; oude rijen wissen gaat via `cssthema_prune_audit`. Beide functies komen uit migratie
0012; de rolnaam gaat als parameter mee en de database quotet hem zelf.
"""

from sqlalchemy import Connection, text

# Precies wat `cssthema_grant_app_role` geeft en afneemt.
_COMPLETE = text("""
SELECT CAST(:role AS text) = current_user OR (
    has_schema_privilege(:role, 'public', 'USAGE')
    AND NOT EXISTS (
        SELECT 1 FROM pg_class c
        WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
          AND CASE WHEN c.relname = 'audit_logs' THEN
                NOT (has_table_privilege(:role, c.oid, 'SELECT')
                     AND has_table_privilege(:role, c.oid, 'INSERT'))
                OR has_table_privilege(:role, c.oid, 'UPDATE, DELETE, TRUNCATE')
              ELSE
                NOT (has_table_privilege(:role, c.oid, 'SELECT')
                     AND has_table_privilege(:role, c.oid, 'INSERT')
                     AND has_table_privilege(:role, c.oid, 'UPDATE')
                     AND has_table_privilege(:role, c.oid, 'DELETE'))
              END
    )
    AND NOT EXISTS (
        SELECT 1 FROM pg_class c
        WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'S'
          AND NOT (has_sequence_privilege(:role, c.oid, 'USAGE')
                   AND has_sequence_privilege(:role, c.oid, 'SELECT')
                   AND has_sequence_privilege(:role, c.oid, 'UPDATE'))
    )
    AND has_function_privilege(:role, 'cssthema_prune_audit(timestamptz)', 'EXECUTE')
    AND NOT has_function_privilege(:role, 'cssthema_grant_app_role(text)', 'EXECUTE')
)
""")


def grant_app_role(connection: Connection, role: str) -> bool:
    """Zet de rechten goed. False: ze klopten al, en er is niets geschreven. Dat telt bij elke
    start: GRANT herschrijft systeemrijen en kan niet op een alleen-lezen database."""
    if connection.scalar(_COMPLETE, {"role": role}):
        return False
    connection.execute(text("SELECT cssthema_grant_app_role(:role)"), {"role": role})
    return True
