"""De foutcode van PostgreSQL uit een fout van SQLAlchemy."""

from sqlalchemy.exc import DBAPIError

# Een slot of een query duurde te lang (de grenzen uit db/session.py), of twee requests wachtten
# op elkaar: de transactie is teruggedraaid en dezelfde vraag kan straks gewoon lukken.
BUSY = frozenset({"55P03", "57014", "40P01", "40001"})


def sqlstate(exc: DBAPIError) -> str | None:
    for candidate in (exc.orig, getattr(exc.orig, "__cause__", None)):
        for attr in ("sqlstate", "pgcode"):
            value = getattr(candidate, attr, None)
            if isinstance(value, str):
                return value
    return None
