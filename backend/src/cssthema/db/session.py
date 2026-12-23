"""Async engine en sessiefabriek."""

import contextlib
import socket
from collections.abc import AsyncIterator
from typing import Any, Literal
from urllib.parse import parse_qs, unquote

from pydantic import PostgresDsn
from sqlalchemy import URL, ExceptionContext, event, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from cssthema.config import Settings

DEFAULT_PORT = 5432
CONNECT_TIMEOUT_S = 10
# Extra seconds the client waits after the statement timeout of the server.
COMMAND_MARGIN_S = 15
# A database that no longer answers (a virtual address that moved, a network that drops packets):
# give up on the connection after this long, instead of after the TCP default of 15 minutes.
DEAD_PEER_S = 15
POOL_RECYCLE_S = 1800
WORKER_STATEMENT_TIMEOUT_S = 600
# A write on a server that became read-only: the old primary after a failover.
READ_ONLY_SQLSTATE = "25006"

Purpose = Literal["api", "public", "worker"]


def connection_url(dsn: PostgresDsn) -> URL:
    """De URL voor SQLAlchemy. Met meerdere hosts (`h1:5432,h2:5432`) zoekt asyncpg bij elke
    nieuwe verbinding de node waarop geschreven kan worden (`target_session_attrs`)."""
    hosts = dsn.hosts()
    if len(hosts) == 1:
        return make_url(str(dsn))
    query: dict[str, str | tuple[str, ...]] = {
        key: values[-1] for key, values in parse_qs(dsn.query or "").items()
    }
    query.setdefault("target_session_attrs", "read-write")
    query["host"] = tuple(f"{host['host']}:{host['port'] or DEFAULT_PORT}" for host in hosts)
    # The user and password stand before the first host.
    username, password = hosts[0]["username"], hosts[0]["password"]
    return URL.create(
        dsn.scheme,
        username=unquote(username) if username else None,
        password=unquote(password) if password else None,
        database=unquote((dsn.path or "").lstrip("/")) or None,
        query=query,
    )


def _watch_peer(connection: Any) -> None:
    """Laat het besturingssysteem een verbinding afbreken waarvan de andere kant weg is."""
    transport = getattr(connection, "_transport", None)
    sock = transport.get_extra_info("socket") if transport is not None else None
    if sock is None or sock.family not in (socket.AF_INET, socket.AF_INET6):
        return
    options = (
        (socket.SOL_SOCKET, "SO_KEEPALIVE", 1),
        (socket.IPPROTO_TCP, "TCP_KEEPIDLE", DEAD_PEER_S),
        (socket.IPPROTO_TCP, "TCP_KEEPINTVL", 5),
        (socket.IPPROTO_TCP, "TCP_KEEPCNT", 3),
        (socket.IPPROTO_TCP, "TCP_USER_TIMEOUT", DEAD_PEER_S * 1000),
    )
    for level, name, value in options:
        with contextlib.suppress(OSError):
            if hasattr(socket, name):  # not every system has them all
                sock.setsockopt(level, getattr(socket, name), value)


def _install_events(engine: AsyncEngine, settings: Settings, statement_timeout: int) -> None:
    limits = {
        "statement_timeout": statement_timeout,
        "lock_timeout": settings.database_lock_timeout,
        "idle_in_transaction_session_timeout": settings.database_idle_transaction_timeout,
    }
    # As statements and not as startup parameters: PgBouncer refuses unknown startup parameters.
    setup = "; ".join(f"SET {name} = '{seconds}s'" for name, seconds in limits.items())

    @event.listens_for(engine.sync_engine, "connect")
    def _on_connect(dbapi_connection: Any, _record: Any) -> None:
        _watch_peer(dbapi_connection.driver_connection)
        dbapi_connection.run_async(lambda connection: connection.execute(setup))

    @event.listens_for(engine.sync_engine, "handle_error")
    def _on_error(context: ExceptionContext) -> None:
        # The connection is fine but the server is the wrong one: SQLAlchemy then renews the
        # whole pool, and new connections find the primary.
        if getattr(context.original_exception, "sqlstate", None) == READ_ONLY_SQLSTATE:
            context.is_disconnect = True


def create_engine(settings: Settings, purpose: Purpose = "api") -> AsyncEngine:
    assert settings.database_url is not None  # filled in by Settings itself
    size, overflow = {
        "api": (settings.database_pool_size, settings.database_max_overflow),
        "public": (settings.database_public_pool_size, 0),
        "worker": (settings.database_worker_pool_size, 0),
    }[purpose]
    statement_timeout = settings.database_statement_timeout
    if purpose == "worker" and statement_timeout:
        # Nightly cleaning may take longer than a request.
        statement_timeout = max(statement_timeout, WORKER_STATEMENT_TIMEOUT_S)
    connect_args: dict[str, Any] = {"timeout": CONNECT_TIMEOUT_S}
    if statement_timeout:
        connect_args["command_timeout"] = statement_timeout + COMMAND_MARGIN_S
    engine = create_async_engine(
        connection_url(settings.database_url),
        pool_size=size,
        max_overflow=overflow,
        pool_pre_ping=True,
        pool_recycle=POOL_RECYCLE_S,
        connect_args=connect_args,
    )
    _install_events(engine, settings, statement_timeout)
    return engine


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def session_scope(maker: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    async with maker() as session:
        yield session
