"""Twee wijzigingen op hetzelfde moment: er gaat er geen verloren."""

import asyncio
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable

import pytest
from httpx import Response
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from cssthema import plugins
from cssthema.config import Settings
from cssthema.db.models import ApiKey, Setting, User
from cssthema.db.models.enums import ApiKeyScope
from cssthema.repositories import users as user_repo
from cssthema.services import api_keys, over, sneeuw, taal
from cssthema.services.context import Actor, ServiceContext
from cssthema.services.errors import InvalidInputError
from tests.integration.api_helpers import Api

KEYS = (plugins.KEY, over.KEY, taal.KEY, sneeuw.KEY)


@pytest.fixture
async def maker(engine: AsyncEngine) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    async def clear() -> None:
        async with engine.begin() as conn:
            await conn.execute(delete(Setting).where(Setting.key.in_(KEYS)))
        plugins.forget()

    await clear()
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await clear()


async def test_plugins_switched_at_once_all_count(
    maker: async_sessionmaker[AsyncSession], settings: Settings
) -> None:
    keys = [plugin.key for plugin in plugins.PLUGINS[:4]]

    async def switch(key: str, enabled: bool) -> None:
        async with maker() as session:
            await plugins.set_enabled(
                session, settings, key, enabled, actor=user_repo.DEV_USER_ID, ip=None
            )

    # The first time the row does not exist yet.
    await asyncio.gather(*(switch(key, False) for key in keys))
    async with maker() as session:
        assert await plugins.disabled(session, settings) >= set(keys)
    await asyncio.gather(*(switch(key, True) for key in keys))
    async with maker() as session:
        assert not await plugins.disabled(session, settings) & set(keys)


async def test_first_save_of_a_setting_can_happen_twice_at_once(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    async def language(code: str) -> None:
        async with maker() as session:
            await taal.save_default(session, code, actor=user_repo.DEV_USER_ID)

    async def links(repo: str) -> None:
        async with maker() as session:
            await over.save_config(
                session,
                repo=repo,
                api_url="",
                docs_url="",
                coffee_url="",
                prerelease=False,
                actor=user_repo.DEV_USER_ID,
            )

    async def snow(slug: str) -> None:
        async with maker() as session:
            item = sneeuw.Snow(slug, True, "12-01", "01-31", 1.0)
            await sneeuw.save(session, [item], actor=user_repo.DEV_USER_ID)
            await session.commit()

    calls: list[tuple[Callable[[str], Awaitable[None]], tuple[str, str]]] = [
        (language, ("nl", "en")),
        (links, ("a/b", "c/d")),
        (snow, ("it-a", "it-b")),
    ]
    await asyncio.gather(*(save(value) for save, values in calls for value in values))


async def test_the_limit_of_api_keys_holds_for_simultaneous_requests(
    maker: async_sessionmaker[AsyncSession],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with maker() as session:
        user = await session.get(User, user_repo.DEV_USER_ID)
        assert user is not None
        used = await session.scalar(
            select(func.count())
            .select_from(ApiKey)
            .where(ApiKey.user_id == user.id, ApiKey.revoked_at.is_(None))
        )
    monkeypatch.setattr(api_keys, "MAX_ACTIVE_PER_USER", (used or 0) + 1)
    name = f"it-{uuid.uuid4().hex[:8]}"

    async def create() -> bool:
        async with maker() as session:
            ctx = ServiceContext(session, settings, Actor(user.id, "x"), None)  # type: ignore[arg-type]
            try:
                await api_keys.create_key(
                    ctx, user, name=name, scopes=[ApiKeyScope.AUDIT_READ], expires_at=None
                )
            except InvalidInputError:
                return False
            return True

    assert sorted(await asyncio.gather(*(create() for _ in range(4)))) == [False] * 3 + [True]
    async with maker() as session:
        for key in await session.scalars(select(ApiKey).where(ApiKey.name == name)):
            key.revoked_at = func.now()
        await session.commit()


async def test_host_change_based_on_an_old_version_is_refused(api: Api) -> None:
    body = {"hostname": f"it-{uuid.uuid4().hex[:8]}.example.be", "styles": ["algemeen"]}
    host = (await api.client.post("/api/v1/hosts", json=body)).json()
    url = f"/api/v1/hosts/{host['id']}"
    based_on = {"if_updated_at": host["updated_at"]}

    async def put(styles: list[str], **extra: str) -> Response:
        return await api.client.put(url, json={**body, "styles": styles, **extra})

    first, second = await asyncio.gather(put(["a-een"], **based_on), put(["b-twee"], **based_on))
    assert sorted((first.status_code, second.status_code)) == [200, 409]
    refused = first if first.status_code == 409 else second
    assert refused.json()["code"] == "state_conflict"
    # Without the field nothing changes for existing scripts.
    assert (await put(["c-drie"])).status_code == 200


async def test_bulk_changes_at_once_all_count(api: Api) -> None:
    body = {"hostname": f"it-{uuid.uuid4().hex[:8]}.example.be", "styles": ["algemeen"]}
    host = (await api.client.post("/api/v1/hosts", json=body)).json()

    async def add(name: str) -> Response:
        return await api.client.post(
            "/api/v1/hosts/bulk",
            json={
                "hostnames": [host["hostname"]],
                "kind": "styles",
                "action": "add",
                "name": name,
            },
        )

    names = [f"it-extra-{i}" for i in range(4)]
    answers = await asyncio.gather(*(add(name) for name in names))
    assert {answer.status_code for answer in answers} == {200}, answers[0].text
    hosts = (await api.client.get("/api/v1/hosts")).json()
    styles = next(h["styles"] for h in hosts if h["id"] == host["id"])
    assert set(names) <= set(styles)


async def test_palette_change_based_on_an_old_version_is_refused(api: Api) -> None:
    created = await api.client.post(
        "/api/v1/palettes",
        json={"name": f"Test palet {uuid.uuid4().hex[:8]}", "tokens": {"bg": "#101010"}},
    )
    palette = created.json()
    url = f"/api/v1/palettes/{palette['id']}"
    body = {"if_updated_at": palette["updated_at"]}
    first = await api.client.patch(url, json={"tokens": {"bg": "#202020"}, **body})
    assert first.status_code == 200, first.text
    second = await api.client.patch(url, json={"tokens": {"bg": "#303030"}, **body})
    assert second.status_code == 409
    again = {"if_updated_at": first.json()["updated_at"]}
    assert (await api.client.patch(url, json={"name": "Anders", **again})).status_code == 200
    assert (await api.client.get(url)).json()["tokens"] == {"bg": "#202020"}
    assert (await api.client.delete(url)).status_code == 204


async def test_palette_is_never_deleted_while_a_theme_starts_using_it(api: Api) -> None:
    for _ in range(5):
        palette = (
            await api.client.post(
                "/api/v1/palettes",
                json={"name": f"Test palet {uuid.uuid4().hex[:8]}", "tokens": {"bg": "#101010"}},
            )
        ).json()
        slug = f"it-{uuid.uuid4().hex[:8]}"
        theme, removed = await asyncio.gather(
            api.client.post(
                "/api/v1/themes", json={"name": slug, "slug": slug, "palette_id": palette["id"]}
            ),
            api.client.delete(f"/api/v1/palettes/{palette['id']}"),
        )
        assert (theme.status_code, removed.status_code) in {(201, 409), (422, 204)}, theme.text
