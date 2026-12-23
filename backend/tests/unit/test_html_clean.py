"""Stored HTML is cleaned with a parser: loose markup can no longer smuggle code past it."""

from html.parser import HTMLParser

import pytest

from cssthema.services.html_clean import clean_html

BYPASSES = [
    "<svg/onload=alert(1)>",
    '<img src="x"onerror="alert(1)">',
    "<img src=x onerror=alert(1)",
    '<a href="jav&#x61;script:alert(1)">x</a>',
    '<a href="java\tscript:alert(1)">x</a>',
    '<a href=" JAVASCRIPT:alert(1)">x</a>',
    '<form><button formaction="javascript:alert(1)">x</button></form>',
    '<iframe srcdoc="<script>alert(1)</script>"></iframe>',
    '<div srcdoc="x" onclick="alert(1)">x</div>',
    "<svg><style><img src=x onerror=alert(1)></style></svg>",
    "<!-- --!><img src=x onerror=alert(1)> -->",
    "<svg><animate attributeName=href values=javascript:alert(1) /></svg>",
    '<meta http-equiv="refresh" content="0;url=https://example.com">',
    '<base href="https://example.com/">',
    '<object data="data:text/html,<script>alert(1)</script>"></object>',
    '<link rel="modulepreload" href="/x.js">',
    '<p>a</p><script>alert(1)</script foo="bar"><p>b</p>',
    '<a href="data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==">x</a>',
]


class _Tags(HTMLParser):
    """What a browser would see as elements and attributes in the cleaned HTML."""

    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.attrs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        self.attrs += [(name, (value or "").lower()) for name, value in attrs]


@pytest.mark.parametrize("html", BYPASSES)
def test_no_code_survives(html: str) -> None:
    out = clean_html(html)
    seen = _Tags()
    seen.feed(out)
    assert not set(seen.tags) & {"script", "iframe", "object", "base", "animate", "embed"}, out
    for name, value in seen.attrs:
        assert not name.startswith("on") and name != "srcdoc", out
        assert "javascript:" not in value and "data:text/html" not in value, out
        assert not (name == "http-equiv" or value == "modulepreload"), out
    # Text inside <style> cannot become a tag (in SVG, <style> content is markup).
    assert "<img src=x" not in out


def test_markup_text_and_styles_are_kept() -> None:
    # Attribute names come out in lower case; the browser restores SVG names such as viewBox.
    html = (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        '<link rel="stylesheet" href="/a.css"><style>.a>.b{color:red}</style></head>'
        '<body><div class="card" data-x="1" style="color:blue"><a href="/x">a &amp; b &lt;c&gt;</a>'
        '<svg viewbox="0 0 1 1"><path d="M0 0" /></svg><template shadowrootmode="open">'
        "<p>in</p></template></div></body></html>"
    )
    assert clean_html(html) == html


def test_style_text_cannot_open_tags() -> None:
    assert clean_html("<style>a::before{content:'<b>'}</style>") == (
        "<style>a::before{content:'\\3c b>'}</style>"
    )
