"""Veilig migreren terwijl andere api's draaien; gebruikt door `migrations/env.py`.

- Eén api tegelijk migreert (advisory lock). Wachten gebeurt met losse pogingen: een query die
  blijft wachten, houdt een snapshot open en daar wacht `CREATE INDEX CONCURRENTLY` weer op.
- Een migratie wacht hoogstens LOCK_TIMEOUT_MS op een tabel. Een langere wachttijd zou alle
  requests op die tabel in de rij zetten; daarom geeft ze op en probeert ze het later opnieuw.
- Is de database al nieuwer dan deze code (een andere node is eerst bijgewerkt), dan start de api
  gewoon: migraties blijven bruikbaar voor de vorige release (zie docs/updating.md).
"""

import contextlib
import time
from collections.abc import Callable, Iterable, Iterator

import structlog
from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError

log = structlog.get_logger(__name__)

MIGRATION_LOCK_ID = 727_001  # willekeurig maar vast
LOCK_WAIT_SECONDS = 600.0
LOCK_TIMEOUT_MS = 5_000
ATTEMPTS = 10
PAUSE_SECONDS = 3.0
# Lock not available, and deadlock: a request held one table and wanted the other.
_TABLE_BUSY = ("55P03", "40P01")


@contextlib.contextmanager
def migration_lock(
    connection: Connection, *, wait: float = LOCK_WAIT_SECONDS, pause: float = 1.0
) -> Iterator[None]:
    started = time.monotonic()
    told = False
    while True:
        got = connection.scalar(text("SELECT pg_try_advisory_lock(:id)"), {"id": MIGRATION_LOCK_ID})
        connection.commit()  # geen open transactie tijdens het wachten
        if got:
            break
        if time.monotonic() - started >= wait:
            message = (
                f"another api has been migrating the database for {wait:.0f} seconds; "
                "check its log, then start this one again"
            )
            raise TimeoutError(message)
        if not told:
            log.info("migration_waiting", detail="another api is migrating the database")
            told = True
        time.sleep(pause)
    try:
        yield
    except BaseException:
        # Opruimen mag de echte fout niet verbergen; het slot vervalt ook met de verbinding.
        with contextlib.suppress(Exception):
            connection.rollback()
            _unlock(connection)
        raise
    _unlock(connection)


def _unlock(connection: Connection) -> None:
    connection.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": MIGRATION_LOCK_ID})
    connection.commit()


def with_lock_timeout(
    connection: Connection,
    migrate: Callable[[], None],
    *,
    attempts: int = ATTEMPTS,
    pause: float = PAUSE_SECONDS,
) -> None:
    """Voert `migrate` uit; wat al gelukt is, blijft staan (één transactie per migratie)."""
    connection.execute(text(f"SET lock_timeout = {LOCK_TIMEOUT_MS}"))
    connection.commit()
    for attempt in range(1, attempts + 1):
        try:
            migrate()
            break
        except DBAPIError as exc:
            connection.rollback()
            if getattr(exc.orig, "sqlstate", None) not in _TABLE_BUSY or attempt == attempts:
                raise
            log.warning("migration_table_busy", attempt=attempt, attempts=attempts)
            time.sleep(pause)
    connection.execute(text("RESET lock_timeout"))
    connection.commit()


def newer_revision(stored: Iterable[str], known: Iterable[str]) -> str | None:
    """De revisie van de database als die nieuwer is dan alles wat deze code kent. Revisies zijn
    oplopende nummers; een onbekende die lager is of anders heet, blijft een fout."""
    numbers = [revision for revision in known if revision.isdecimal()]
    newest = max(numbers, default="")
    for revision in stored:
        if revision.isdecimal() and len(revision) == len(newest) and revision > newest:
            return revision
    return None
