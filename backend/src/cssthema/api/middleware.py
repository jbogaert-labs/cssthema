"""Request-ID en access-logging.

Pure ASGI-middleware (geen BaseHTTPMiddleware): zo krijgt ook een response die buiten
deze middleware wordt opgebouwd een X-Request-ID, en wordt elke request gelogd, ook
als de app een onverwachte exceptie gooit.
"""

import re
import time
import uuid

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from cssthema import locales
from cssthema.logging import get_logger

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

log = get_logger("cssthema.access")


def default_language(scope: Scope) -> str | None:
    """The installation's chosen default language (main.py, api/v1/taal.py), if any."""
    app = scope.get("app")
    state = getattr(app, "state", None)
    value = getattr(state, "request_language", None)
    return value if isinstance(value, str) else None


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = Headers(scope=scope).get(REQUEST_ID_HEADER, "")
        request_id = incoming if _VALID_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        # Gedeeld met request.state, ook in de exception handlers buiten deze middleware.
        scope.setdefault("state", {})["request_id"] = request_id
        # Taal voor vertaalde velden in het antwoord (cssthema.locales).
        locales.set_current(
            locales.request_language(
                Headers(scope=scope).get("accept-language"), default_language(scope)
            )
        )
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        status = 500
        started = time.perf_counter()
        api = str(scope.get("path", "")).startswith("/api/")

        async def send_with_request_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers[REQUEST_ID_HEADER] = request_id
                # API answers hold personal data and tokens: never in a browser or proxy cache,
                # unless the endpoint chose its own caching.
                if api and "cache-control" not in headers:
                    headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            log.info(
                "request",
                method=scope["method"],
                path=scope["path"],
                status=status,
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
            )
