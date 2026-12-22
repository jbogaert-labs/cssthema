"""A setting that is not a valid URL or header gives an error, never a crash."""

import asyncio

import httpx
import pytest

from cssthema.services import ntfy


def config(**changes: str) -> ntfy.Config:
    values: dict[str, str] = {
        "url": "https://ntfy.example.com",
        "topic": "cssthema",
        "token": "tk_abc",
        "click_base": "https://dash.example.com",
    }
    values.update(changes)
    return ntfy.Config(
        url=values["url"],
        url_source="instelling",
        topic=values["topic"],
        topic_source="instelling",
        token=values["token"],
        token_source="instelling",
        token_ok=True,
        min_priority="min",
        click_base=values["click_base"],
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"click_base": "https://dashé.example.com"},
        {"token": "tk_é"},
        {"url": "https://[::1"},
    ],
)
def test_invalid_settings_give_an_error(changes: dict[str, str]) -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(200))

    async def run() -> tuple[bool, str | None]:
        async with httpx.AsyncClient(transport=transport) as http:
            return await ntfy.send(config(**changes), "Titel", "Tekst", http=http)

    sent, error = asyncio.run(run())
    assert sent is False and error is not None
