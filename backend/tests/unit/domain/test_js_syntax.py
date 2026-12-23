"""Syntax check of host scripts: a broken script stays out of the bundle, the rest runs."""

from pathlib import Path

import pytest

from cssthema.domain import hosts, js_syntax

THEMES = Path(__file__).resolve().parents[4] / "themes"


@pytest.mark.parametrize(
    "source",
    [
        "a = /[}]/g; b();",
        "x = `a${ {b: 1}.b }c`;",
        "if (a) { b() }\n/x/.test(y)",
        "if (x) /a/.test(y);",
        "let a = b / c / d;",
        "// }\n/* { */ f('}', \"{\")",
        "var s = 'a\\\r\nb';",
        "a?.b ?? c; class A { #x = 1; static { } }",
        "(async () => { for await (const x of y) {} })();",
    ],
)
def test_valid_code_passes(source: str) -> None:
    assert js_syntax.check(source) is None


@pytest.mark.parametrize(
    ("source", "line"),
    [
        ("var = 5;", 1),
        ("a();\nlet b = ;\nc();", 2),
        ("function a() {\n  return 1;", 2),
        ("var x = 'abc\n", 1),
        ("/* never closed", 1),
    ],
)
def test_broken_code_is_found(source: str, line: int) -> None:
    problem = js_syntax.check(source)
    assert problem is not None and problem.line == line


def test_bundled_scripts_pass() -> None:
    scripts = list(THEMES.rglob("*.js"))
    assert scripts
    assert [p.name for p in scripts if js_syntax.check(p.read_text())] == []


def test_a_broken_script_is_left_out_of_the_bundle() -> None:
    bundle = hosts.build_js(
        "app.example",
        "app.example",
        [
            hosts.Part("kapot", "var = 5;\n", "bestand"),
            hosts.Part("goed", "window.ok = 1;\n", "bestand"),
        ],
        enabled=True,
    )
    assert "var = 5;" not in bundle
    assert 'console.error("cssthema:", "script kapot left out: line 1' in bundle
    assert "window.ok = 1;" in bundle
