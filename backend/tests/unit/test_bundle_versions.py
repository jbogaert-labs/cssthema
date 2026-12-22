"""A bundle carries at most as many versions as an import accepts, always with the live one."""

from dataclasses import dataclass

from cssthema.services.import_export import MAX_BUNDLE_VERSIONS, bundle_versions


@dataclass
class V:
    version_number: int


def numbers(items: list[V]) -> list[int]:
    return [v.version_number for v in items]


def test_small_themes_keep_every_version() -> None:
    versions = [V(n) for n in (3, 1, 2)]
    assert numbers(bundle_versions(versions, 2)) == [1, 2, 3]


def test_long_history_keeps_the_newest_and_the_live_version() -> None:
    total = MAX_BUNDLE_VERSIONS + 5
    versions = [V(n) for n in range(1, total + 1)]
    newest = bundle_versions(versions, total)
    assert len(newest) == MAX_BUNDLE_VERSIONS
    assert numbers(newest)[0] == 6 and numbers(newest)[-1] == total

    with_old_live = bundle_versions(versions, 2)
    assert len(with_old_live) == MAX_BUNDLE_VERSIONS
    assert numbers(with_old_live)[0] == 2 and numbers(with_old_live)[-1] == total
