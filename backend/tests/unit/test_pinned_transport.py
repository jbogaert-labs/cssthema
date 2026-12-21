"""Uitgaande verzoeken verbinden met het gecontroleerde adres (CT-08, DNS rebinding)."""

import asyncio
import socket
from typing import Any

import httpx
import pytest

from cssthema.services import url_import


def _resolve_to(monkeypatch: pytest.MonkeyPatch, *answers: str) -> list[str]:
    """Elke DNS-vraag krijgt het volgende antwoord (het laatste blijft)."""
    asked: list[str] = []
    queue = list(answers)

    async def fake(host: str, port: Any, **_: Any) -> list[Any]:
        asked.append(host)
        address = queue.pop(0) if len(queue) > 1 else queue[0]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port))]

    monkeypatch.setattr(
        asyncio.BaseEventLoop, "getaddrinfo", lambda self, host, port, **kw: fake(host, port, **kw)
    )
    return asked


async def test_connects_to_the_checked_address_with_the_original_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _resolve_to(monkeypatch, "192.0.2.10")
    seen: list[httpx.Request] = []

    async def sent(self: Any, request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, text="ok", request=request)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", sent)
    async with httpx.AsyncClient(transport=url_import.PinnedTransport()) as client:
        response = await client.get("https://app.example.test/pad?x=1")
    assert response.status_code == 200
    request = seen[0]
    assert request.url.host == "192.0.2.10"
    assert request.url.path == "/pad" and request.url.query == b"x=1"
    assert request.headers["host"] == "app.example.test"
    assert request.extensions["sni_hostname"] == "app.example.test"


async def test_a_name_that_rebinds_to_the_machine_itself_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Eerst een LAN-adres (de controle in _Fetcher.get), daarna 127.0.0.1 (de verbinding).
    _resolve_to(monkeypatch, "192.0.2.10", "127.0.0.1")
    connected: list[httpx.Request] = []

    async def sent(self: Any, request: httpx.Request) -> httpx.Response:
        connected.append(request)
        return httpx.Response(200, request=request)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", sent)
    await url_import.check_url("http://rebind.example.test/")
    async with httpx.AsyncClient(transport=url_import.PinnedTransport()) as client:
        with pytest.raises(httpx.ConnectError):
            await client.get("http://rebind.example.test/")
    assert connected == []


@pytest.mark.parametrize("address", ["127.0.0.1", "169.254.169.254", "169.254.1.1"])
async def test_blocked_addresses_never_connect(
    monkeypatch: pytest.MonkeyPatch, address: str
) -> None:
    _resolve_to(monkeypatch, address)
    async with httpx.AsyncClient(transport=url_import.PinnedTransport()) as client:
        with pytest.raises(httpx.ConnectError):
            await client.get("http://intern.example.test/")
