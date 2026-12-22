"""Many themes at once (the standard set on first start): nginx is refreshed once at the end."""

from tests.integration.api_helpers import Api, unique_slug


async def test_refresh_waits_until_the_end(api: Api) -> None:
    delivery = api.app.state.css_delivery
    slugs = [unique_slug() for _ in range(3)]
    api.refresh_calls.clear()
    async with delivery.deferred_refresh():
        for slug in slugs:
            assert await delivery.invalidate([slug]) is None
        assert api.refresh_calls == []  # nothing during the batch
    await delivery.drain()
    for slug in slugs:
        assert f"/{slug}.css" in api.refresh_calls


async def test_nginx_not_up_gives_one_attempt(api: Api) -> None:
    delivery = api.app.state.css_delivery
    api.refresh_status = 502
    api.refresh_calls.clear()
    async with delivery.deferred_refresh():
        for _ in range(5):
            assert await delivery.invalidate([unique_slug()]) is None
    await delivery.drain()
    assert len(api.refresh_calls) == 1


async def test_other_publications_are_not_deferred(api: Api) -> None:
    delivery = api.app.state.css_delivery
    slug = unique_slug()
    api.refresh_calls.clear()
    await delivery.invalidate([slug])
    assert f"/{slug}.css" in api.refresh_calls
