"""Alembic op een eigen database (fixture `database` in conftest.py)."""

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy.engine import URL

BACKEND = Path(__file__).parents[2]


def dsn(url: URL) -> str:
    return url.set(drivername="postgresql+asyncpg").render_as_string(hide_password=False)


def alembic(url: URL, *args: str) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND,
        env={**os.environ, "DATABASE_URL": dsn(url)},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
