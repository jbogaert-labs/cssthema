"""Rechten voor een aparte app-rol (MIGRATION_DATABASE_URL).

Draaien de migraties met de eigenaar en de app met een eigen rol, dan krijgt die rol na elke
migratie (idempotent) lezen en schrijven op de tabellen, maar op `audit_logs` alleen lezen en
toevoegen; oude rijen wissen gaat via `cssthema_prune_audit`. Beide functies komen uit migratie
0012; de rolnaam gaat als parameter mee en de database quotet hem zelf.
"""

from sqlalchemy import Connection, text


def grant_app_role(connection: Connection, role: str) -> None:
    connection.execute(text("SELECT cssthema_grant_app_role(:role)"), {"role": role})
