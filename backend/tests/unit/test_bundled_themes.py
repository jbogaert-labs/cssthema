"""Meegeleverde thema's en scripts: wat bij het starten aangeboden wordt."""

from pathlib import Path

from cssthema.config import Settings
from cssthema.services import bundled_themes
from cssthema.services.huisstijl_service import _repo_styles

THEMES = Path(__file__).resolve().parents[3] / "themes"


def test_repo_scripts_finds_algemeen_gloed_and_effects() -> None:
    scripts = bundled_themes.repo_scripts(THEMES)
    assert "algemeen.js" in scripts
    assert "eigen-gloed.js" in scripts
    effects = {name for name in scripts if name.startswith("eff-")}
    assert {"eff-sneeuw.js", "eff-vuurwerk.js", "eff-kompas.js"} <= effects
    assert all(path.is_file() for path in scripts.values())


def test_repo_scripts_first_folder_wins(tmp_path: Path) -> None:
    (tmp_path / "eigen").mkdir()
    (tmp_path / "a.js").write_text("// top")
    (tmp_path / "eigen" / "a.js").write_text("// eigen")
    (tmp_path / "eigen" / "b.js").write_text("// b")
    scripts = bundled_themes.repo_scripts(tmp_path)
    assert scripts["a.js"] == tmp_path / "a.js"
    assert scripts["b.js"] == tmp_path / "eigen" / "b.js"


def test_every_kind_of_bundled_theme_is_offered() -> None:
    styles = _repo_styles(THEMES)
    for name in ("alg-kern", "alg-var-nord", "alg-var-koraal", "eigen-media", "eigen-var-nord"):
        assert name in styles
    # The hand-made colour variant Cloud and its scripts.
    assert {"alg-var-wolk", "eigen-var-wolk"} <= set(styles)
    scripts = bundled_themes.repo_scripts(THEMES)
    assert {"eff-wolk.js", "eff-winter.js"} <= set(scripts)


def test_bundled_themes_on_by_default() -> None:
    assert Settings.model_fields["bundled_themes"].default is True


def test_standard_set_leaves_out_own_pages_and_untested_themes() -> None:
    patterns = bundled_themes.not_bundled(THEMES)
    assert "alg-www" in patterns and "eigen-*" in patterns
    assert not bundled_themes.is_bundled("alg-www", "", patterns)
    assert not bundled_themes.is_bundled("eigen-var-nord", "", patterns)
    assert not bundled_themes.is_bundled("alg-vaultx", "", patterns)
    assert not bundled_themes.is_bundled("hs-vaultx", "", patterns)
    assert bundled_themes.is_bundled("alg-vaultwarden", "", patterns)
    assert not bundled_themes.is_bundled("alg-x", "/* rules are NOT tested when signed in */", [])
    assert not bundled_themes.is_bundled("alg-x", "/* ... zijn NIET getest op ... */", [])
    assert bundled_themes.is_bundled("alg-kern", "/* tested */", patterns)
    assert bundled_themes.is_bundled("algemeen", "", patterns)


def test_not_bundled_file_is_optional(tmp_path: Path) -> None:
    assert bundled_themes.not_bundled(tmp_path) == []
