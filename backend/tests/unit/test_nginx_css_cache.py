"""Public bundles in the nginx cache: the cache key is $uri, so the upstream must get $uri too.

With a bare `proxy_pass http://cssthema_api;` nginx forwards the raw request line. A request for
`/host/./x.css` is normalised to the key of `/host/x.css`, but the api sees the raw path, answers
404, and that 404 was cached for everyone (cache poisoning without an account).
"""

import re
from pathlib import Path

ROOT = Path(__file__).parents[3]
CONF = (ROOT / "docker/nginx/conf.d/cssthema.conf").read_text(encoding="utf-8")
CACHE = (ROOT / "docker/nginx/snippets/css-cache.conf").read_text(encoding="utf-8")


def _cached_proxy_passes() -> list[str]:
    """The `proxy_pass` line of every location that includes the CSS cache snippet."""
    found: list[str] = []
    cached = False
    for line in CONF.splitlines():
        stripped = line.strip()
        if stripped.startswith("location "):
            cached = False
        elif "css-cache.conf" in stripped:
            cached = True
        elif stripped.startswith("proxy_pass") and cached:
            found.append(stripped)
    return found


def test_cached_locations_forward_the_normalised_uri() -> None:
    passes = _cached_proxy_passes()
    assert len(passes) == 4, passes
    assert all(line == "proxy_pass http://cssthema_api$uri;" for line in passes), passes


def test_errors_are_only_cached_when_the_api_says_so() -> None:
    assert "proxy_cache_valid      404" not in CACHE
    assert not re.search(r"proxy_cache_valid\s+(any|4\d\d)", CACHE)
