"""Verbinding met de database: één adres, of de nodes van een cluster."""

import pytest
from pydantic import PostgresDsn
from sqlalchemy.dialects.postgresql.asyncpg import dialect

from cssthema.config import Settings
from cssthema.db.session import connection_url, create_engine


def _args(url: str) -> dict[str, object]:
    _, kwargs = dialect().create_connect_args(connection_url(PostgresDsn(url)))
    return dict(kwargs)


def test_one_host_is_passed_on_unchanged() -> None:
    args = _args("postgresql+asyncpg://app:p%40ss@db.example.com:5433/css")
    assert args["host"] == "db.example.com" and args["port"] == 5433
    assert args["user"] == "app" and args["password"] == "p@ss"
    assert "target_session_attrs" not in args


def test_several_hosts_look_for_the_node_that_accepts_writes() -> None:
    args = _args("postgresql+asyncpg://app:p%40ss@db1.example.com,db2.example.com:5433/css")
    assert args["host"] == ["db1.example.com", "db2.example.com"]
    assert args["port"] == [5432, 5433]
    assert args["user"] == "app" and args["password"] == "p@ss"
    assert args["database"] == "css"
    assert args["target_session_attrs"] == "read-write"


def test_own_target_session_attrs_is_kept() -> None:
    args = _args(
        "postgresql+asyncpg://a:b@db1.example.com,db2.example.com/css?target_session_attrs=any"
    )
    assert args["target_session_attrs"] == "any"


def test_postgres_host_with_several_nodes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    settings = Settings(
        _env_file=None,
        postgres_host="db1.example.com, db2.example.com:5433",
        postgres_port=5444,
        postgres_password="a/b#c?d",
    )
    assert settings.database_url is not None
    args = _args(str(settings.database_url))
    assert args["host"] == ["db1.example.com", "db2.example.com"]
    assert args["port"] == [5444, 5433]
    assert args["password"] == "a/b#c?d"


def test_worker_and_public_pool_are_small(settings: Settings) -> None:
    sizes = {
        purpose: create_engine(settings, purpose).pool.size()  # type: ignore[arg-type,attr-defined]
        for purpose in ("api", "public", "worker")
    }
    assert sizes == {"api": 10, "public": 5, "worker": 5}
