"""Liveness en readiness (buiten /api/v1, zie docs/05 § 4.11)."""

import asyncio
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from sqlalchemy import text

from cssthema import __version__

router = APIRouter(tags=["health"])

# Een afhankelijkheid die de verbinding aanneemt maar niet antwoordt, telt als "error".
PROBE_TIMEOUT_S = 2.0
DATABASE_QUERY = (
    "SELECT pg_encoding_to_char(encoding), "
    "pg_is_in_recovery() OR current_setting('default_transaction_read_only')::boolean "
    "FROM pg_database WHERE datname = current_database()"
)


class HealthStatus(BaseModel):
    status: Literal["ok", "unavailable"]
    checks: dict[str, Literal["ok", "error"]] = {}
    version: str | None = None


def _local(request: Request) -> bool:
    """De versie alleen voor de machine zelf (monitoring op 127.0.0.1): /healthz staat ook op
    het publieke CSS-domein."""
    host = request.client.host if request.client else ""
    return host in {"127.0.0.1", "::1", "localhost"}


@router.get("/healthz", response_model=HealthStatus, operation_id="health_live")
async def healthz(request: Request) -> HealthStatus:
    return HealthStatus(status="ok", version=__version__ if _local(request) else None)


@router.get(
    "/readyz",
    response_model=HealthStatus,
    responses={503: {"model": HealthStatus}},
    operation_id="health_ready",
)
async def readyz(request: Request, response: Response) -> HealthStatus:
    checks: dict[str, Literal["ok", "error"]] = {}
    try:
        async with asyncio.timeout(PROBE_TIMEOUT_S):
            async with request.app.state.public_engine.connect() as conn:
                encoding, read_only = (await conn.execute(text(DATABASE_QUERY))).one()
        checks["database"] = "ok"
        # A standby answers but cannot save anything. Connections to it are closed, so the next
        # ones go to the new primary (through a virtual address, a proxy or a list of hosts).
        checks["database_writable"] = "error" if read_only else "ok"
        if read_only:
            await request.app.state.public_engine.dispose()
            await request.app.state.engine.dispose()
        # Een database in SQL_ASCII geeft een fout 500 bij elke é of ë (deploy/debian).
        checks["database_encoding"] = "ok" if encoding == "UTF8" else "error"
    except Exception:  # inclusief TimeoutError
        checks["database"] = "error"
    try:
        async with asyncio.timeout(PROBE_TIMEOUT_S):
            await request.app.state.redis.ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "error"

    ok = all(v == "ok" for v in checks.values())
    if not ok:
        response.status_code = 503
    return HealthStatus(
        status="ok" if ok else "unavailable",
        checks=checks,
        version=__version__ if _local(request) else None,
    )
