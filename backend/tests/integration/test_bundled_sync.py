"""Bundled themes never overwrite a theme of the user's own, also not an unpublished draft."""

from pathlib import Path

from sqlalchemy import delete, select

from cssthema.db.models import Setting
from cssthema.services import bundled_themes
from tests.integration.api_helpers import Api, unique_slug


async def test_bundled_theme_leaves_an_existing_draft_alone(api: Api, tmp_path: Path) -> None:
    slug = unique_slug()
    themes_dir = tmp_path / "themes"
    (themes_dir / "apps").mkdir(parents=True)
    (themes_dir / "apps" / f"{slug}.css").write_text("body { color: blue; }\n")
    own = await api.create_theme(slug=slug, name=slug, css="body { color: red; }")

    state = api.app.state
    settings = state.settings.model_copy(update={"themes_dir": themes_dir})
    async with state.sessionmaker() as session:
        before = await session.get(Setting, bundled_themes.KEY)
        saved = dict(before.value) if before else None
    try:
        added = await bundled_themes.sync(state.sessionmaker, state.css_delivery, settings)
        assert slug not in added
        detail = (await api.client.get(f"/api/v1/themes/{own['id']}")).json()
        assert detail["published_version"] is None
        assert detail["lock_version"] == own["lock_version"]
    finally:
        async with state.sessionmaker() as session:
            if saved is None:
                await session.execute(delete(Setting).where(Setting.key == bundled_themes.KEY))
            else:
                row = (
                    await session.execute(select(Setting).where(Setting.key == bundled_themes.KEY))
                ).scalar_one()
                row.value = saved
            await session.commit()
