"""Nachtelijke opkuis (services/retention.py) en de tellers die de CSS niet meer lezen."""

import os
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from cssthema.repositories import themes as theme_repo
from cssthema.services import retention, storage
from tests.integration.api_helpers import Api, unique_slug


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Zoals in de worker: met echte commits."""
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        yield session


async def _versions(session: AsyncSession, theme: dict[str, Any]) -> list[int]:
    query = text(
        "SELECT version_number FROM theme_versions WHERE theme_id = CAST(:id AS uuid) ORDER BY 1"
    )
    return list(await session.scalars(query, {"id": theme["id"]}))


async def test_old_versions_go_but_live_and_rollback_sources_stay(
    api: Api, session: AsyncSession
) -> None:
    theme = await api.create_theme(css="a{color:red}")
    for number in range(1, 7):
        await api.save_draft(theme, f"a{{color:#00000{number}}}")
        await api.publish(theme)
    rollback = await api.client.post(
        f"/api/v1/themes/{theme['id']}/rollback",
        json={"version_number": 2},
        headers={"If-Match": f'"lv-{theme["lock_version"]}"'},
    )
    assert rollback.status_code == 201, rollback.text
    theme["lock_version"] = int(rollback.headers["ETag"].strip('"').removeprefix("lv-"))
    other = await api.published_theme()

    assert await retention.prune_versions(session, 0) == 0
    assert await _versions(session, theme) == [1, 2, 3, 4, 5, 6, 7]
    # v7 is live and goes back to v2, so v2 stays although it is old.
    assert await retention.prune_versions(session, 2) >= 4
    assert await _versions(session, theme) == [2, 6, 7]
    assert await _versions(session, other) == [1]
    assert (await api.client.get(f"/{theme['slug']}.css")).status_code == 200
    # The theme still works: a new version, and numbers are never used again.
    await api.save_draft(theme, "a{color:blue}")
    assert (await api.publish(theme))["version_number"] == 8
    assert await retention.prune_versions(session, 1) >= 2
    assert await _versions(session, theme) == [8]


async def test_trash_and_old_redirects(api: Api, session: AsyncSession) -> None:
    old, recent, active = [await api.published_theme() for _ in range(3)]
    for theme in (old, recent):
        await api.client.delete(
            f"/api/v1/themes/{theme['id']}", headers={"If-Match": f'"lv-{theme["lock_version"]}"'}
        )
    await session.execute(
        text(
            "UPDATE themes SET deleted_at = now() - interval '40 days'"
            " WHERE id = CAST(:id AS uuid) AND deleted_at IS NOT NULL"
        ),
        {"id": old["id"]},
    )
    gone, kept = unique_slug(), unique_slug()
    for slug, days in ((gone, 91), (kept, 89)):
        await session.execute(
            text(
                "INSERT INTO theme_slug_redirects (old_slug, theme_id, created_at) VALUES"
                " (:slug, CAST(:id AS uuid), now() - make_interval(days => :days))"
            ),
            {"slug": slug, "id": active["id"], "days": days},
        )
    await session.commit()

    assert await retention.empty_trash(session, 0) == 0
    assert await retention.empty_trash(session, 30) >= 1
    left = set(await session.scalars(text("SELECT id::text FROM themes")))
    assert old["id"] not in left and {recent["id"], active["id"]} <= left
    assert await _versions(session, old) == []

    assert await retention.prune_redirects(session) >= 1
    slugs = set(await session.scalars(text("SELECT old_slug FROM theme_slug_redirects")))
    assert gone not in slugs and kept in slugs


async def test_a_palette_in_use_stays(api: Api, session: AsyncSession) -> None:
    ids = []
    for _ in range(2):
        created = await api.client.post(
            "/api/v1/palettes", json={"name": f"Test {unique_slug()}", "tokens": {"bg": "#101010"}}
        )
        ids.append(created.json()["id"])
    used, unused = ids
    await api.published_theme(css="a{color:var(--ct-bg)}", palette_id=used)
    await session.execute(
        text("UPDATE palettes SET deleted_at = now() - interval '40 days' WHERE id = ANY(:ids)"),
        {"ids": ids},
    )
    await session.commit()
    await retention.empty_trash(session, 30)
    left = set(await session.scalars(text("SELECT id::text FROM palettes")))
    assert used in left and unused not in left


async def test_files_without_a_row_go_after_a_day(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    await storage.lock(session)
    asset = await storage.put(session, tmp_path, unique_slug().encode(), "text/plain")
    await session.commit()
    known = tmp_path / asset.storage_key
    folder = known.parent
    old, new = folder / "oud", folder / "nieuw"
    for path in (old, new):
        path.write_text("x")
    yesterday = time.time() - 2 * retention.ORPHAN_AGE_S
    for path in (known, old):
        os.utime(path, (yesterday, yesterday))
    assert await retention.remove_orphans(session, tmp_path) == 1
    assert known.exists() and new.exists() and not old.exists()
    # Nearly everything unknown: more likely the wrong database than leftovers.
    monkeypatch.setattr(retention, "SUSPICIOUS_ORPHANS", 3)
    for number in range(5):
        path = folder / f"wees{number}"
        path.write_text("x")
        os.utime(path, (yesterday, yesterday))
    assert await retention.remove_orphans(session, tmp_path) == 0
    assert (folder / "wees0").exists()
    await session.delete(asset)
    await session.commit()


async def test_changed_drafts_are_counted_without_reading_css(
    api: Api, session: AsyncSession
) -> None:
    before = await theme_repo.theme_counts(session)
    theme = await api.published_theme(css="a{color:red}")
    assert (await theme_repo.theme_counts(session)).draft_dirty == before.draft_dirty
    await api.save_draft(theme, "a{color:tan}")  # same length
    assert (await theme_repo.theme_counts(session)).draft_dirty == before.draft_dirty + 1
    detail = (await api.client.get(f"/api/v1/themes/{theme['id']}")).json()
    assert detail["draft_dirty"] is True


async def test_host_health_asks_for_all_names_at_once(api: Api, engine: AsyncEngine) -> None:
    theme = await api.published_theme()
    hosts = [f"{unique_slug()}.example.be" for _ in range(6)]
    missing = [unique_slug() for _ in range(3)]
    for name in hosts:
        body = {"hostname": name, "styles": [theme["slug"], *missing], "scripts": ["ontbreekt"]}
        assert (await api.client.post("/api/v1/hosts", json=body)).status_code == 201
    await api.client.get("/api/v1/hosts/health")
    count = 0

    def counted(*_args: object) -> None:
        nonlocal count
        count += 1

    sync_engine = api.app.state.engine.sync_engine
    event.listen(sync_engine, "before_cursor_execute", counted)
    try:
        overview = (await api.client.get("/api/v1/hosts/health")).json()
    finally:
        event.remove(sync_engine, "before_cursor_execute", counted)
    rows = {host["hostname"]: host for host in overview["hosts"]}
    for name in hosts:
        assert rows[name]["missing_styles"] == missing
        assert rows[name]["missing_scripts"] == ["ontbreekt"]
    assert count < 20
