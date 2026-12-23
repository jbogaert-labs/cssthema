"""Rough syntax check of host scripts: a broken script stays out of the bundle, the rest runs."""

from pathlib import Path

import pytest

from cssthema.domain import hosts, js_balance

THEMES = Path(__file__).resolve().parents[4] / "themes"


@pytest.mark.parametrize(
    "source",
    [
        "a = /[}]/g; b();",
        "x = `a${ {b: 1}.b }c`;",
        "if (a) { b() }\n/x/.test(y)",
        "let a = b / c / d;",
        "// }\n/* { */ f('}', \"{\")",
        "return typeof /a/;",
    ],
)
def test_valid_code_passes(source: str) -> None:
    assert js_balance.check(source) is None


@pytest.mark.parametrize(
    ("source", "line"),
    [
        ("function a() {\n  return 1;", 1),
        ("var x = 'abc\n", 1),
        ("f(\n]", 2),
        ("/* never closed", 1),
        ("x = `open ${a}", 1),
    ],
)
def test_broken_code_is_found(source: str, line: int) -> None:
    problem = js_balance.check(source)
    assert problem is not None and problem.line == line


def test_bundled_scripts_pass() -> None:
    scripts = list(THEMES.rglob("*.js"))
    assert scripts
    assert [p.name for p in scripts if js_balance.check(p.read_text())] == []


def test_a_broken_script_is_left_out_of_the_bundle() -> None:
    bundle = hosts.build_js(
        "app.example",
        "app.example",
        [
            hosts.Part("kapot", "function a() {\n", "bestand"),
            hosts.Part("goed", "window.ok = 1;\n", "bestand"),
        ],
        enabled=True,
    )
    assert "function a() {" not in bundle
    assert 'console.error("cssthema:", "script kapot left out: line 1' in bundle
    assert "window.ok = 1;" in bundle
