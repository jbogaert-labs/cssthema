"""A race on a new theme name is always a 409, never a 500."""

import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError

from cssthema.services import theme_service
from cssthema.services.errors import SlugConflictError


class _Session:
    def __init__(self, error: Exception) -> None:
        self.error = error
        self.rolled_back = False

    async def flush(self) -> None:
        raise self.error

    async def commit(self) -> None:  # pragma: no cover - flush fails first
        raise AssertionError

    async def rollback(self) -> None:
        self.rolled_back = True


def _error(cls: Any, state: str) -> DBAPIError:
    orig = Exception("db")
    orig.sqlstate = state  # type: ignore[attr-defined]
    return cls("INSERT", {}, orig)


@pytest.mark.parametrize(
    ("cls", "state"),
    [(OperationalError, "40P01"), (OperationalError, "40001"), (IntegrityError, "23505")],
)
async def test_a_race_on_create_is_a_slug_conflict(cls: Any, state: str) -> None:
    session = _Session(_error(cls, state))
    ctx: Any = SimpleNamespace(session=session)
    with pytest.raises(SlugConflictError):
        await theme_service.store_new_theme(ctx, uuid.uuid4(), "media")
    assert session.rolled_back


async def test_other_database_errors_are_not_hidden() -> None:
    session = _Session(_error(OperationalError, "57P01"))
    ctx: Any = SimpleNamespace(session=session)
    with pytest.raises(OperationalError):
        await theme_service.store_new_theme(ctx, uuid.uuid4(), "media")
