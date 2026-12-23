"""De nachtelijke opkuis gaat door als één onderdeel mislukt."""

from contextlib import asynccontextmanager
from typing import Any

import pytest

from cssthema.config import Settings
from cssthema.services import ntfy, retention, service_catalog
from cssthema.worker import WorkerSettings, clean_up


async def test_one_failing_step_does_not_stop_the_others(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def step(name: str, fail: bool = False) -> Any:
        async def run(*_args: Any, **_kwargs: Any) -> int:
            calls.append(name)
            if fail:
                raise RuntimeError("kapot")
            return 1

        return run

    monkeypatch.setattr(retention, "prune_redirects", step("redirects"))
    monkeypatch.setattr(retention, "prune_versions", step("versions", fail=True))
    monkeypatch.setattr(retention, "empty_trash", step("trash"))
    monkeypatch.setattr(service_catalog, "expire_agent_snapshots", step("agent"))
    monkeypatch.setattr(retention, "remove_orphans", step("files"))
    monkeypatch.setattr(ntfy, "report", step("report"))

    @asynccontextmanager
    async def session() -> Any:
        yield None

    with pytest.raises(RuntimeError, match="kapot"):
        await clean_up({"settings": Settings(), "sessionmaker": session})
    assert calls == ["redirects", "versions", "trash", "agent", "files", "report"]
    assert clean_up in WorkerSettings.functions


def test_nothing_a_user_may_want_back_goes_by_default() -> None:
    settings = Settings()
    assert settings.theme_versions_keep == 0
    assert settings.trash_retention_days == 0
    assert settings.agent_snapshot_retention_days == 0
