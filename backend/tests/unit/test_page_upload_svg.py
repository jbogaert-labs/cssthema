"""A fetched or uploaded SVG is only ever an image: never inline, never a document of its own."""

import base64

from cssthema.services import page_upload

EVIL_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" onload="top.__svgRan=1" width="10" height="10">'
    b"<script>top.__svgRan=1</script><rect width='10' height='10' fill='red'/></svg>"
)


def _rewrite(html: str) -> str:
    files = page_upload._Files({"index.html": html.encode(), "img/evil.svg": EVIL_SVG})
    out, _, _ = page_upload._rewrite_html(html, "", files)
    return out


def test_svg_with_script_becomes_an_image_only() -> None:
    html = (
        '<img src="img/evil.svg">'
        '<div style="background: url(img/evil.svg)"></div>'
        '<a href="img/evil.svg">open</a>'
        '<map><area href="img/evil.svg"></map>'
        "<a href='data:image/svg+xml;base64,PHN2Zz4='>x</a>"
    )
    out = _rewrite(html)
    data_url = "data:image/svg+xml;base64," + base64.b64encode(EVIL_SVG).decode()
    # As an image: in <img src> and in a CSS background, where a browser never runs its script.
    assert f'<img src="{data_url}">' in out
    assert f"url(&quot;{data_url}&quot;)" in out
    # Never as a document: links to an embedded file point nowhere.
    assert '<a href="#">open</a>' in out
    assert '<area href="#">' in out
    assert '<a href="#">x</a>' in out
    # The SVG is never placed inline in the page.
    assert "<svg" not in out.lower()
    assert "<script" not in out.lower()


def test_links_to_real_pages_stay() -> None:
    html = '<a href="https://example.com/help">help</a><a href="/settings">settings</a>'
    assert _rewrite(html) == html
