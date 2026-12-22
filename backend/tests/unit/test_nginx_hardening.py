"""nginx: X-Forwarded-Proto only from trusted proxies, and no foreign symlinks in css-files."""

import re
from pathlib import Path

ROOT = Path(__file__).parents[3]
CONF = (ROOT / "docker/nginx/conf.d/cssthema.conf").read_text()
SNIPPET = (ROOT / "docker/nginx/snippets/proxy-api.conf").read_text()


def _directives(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if not line.lstrip().startswith("#")]


def test_forwarded_proto_comes_from_trusted_peers_only() -> None:
    proto = [d for d in _directives(SNIPPET) if d.startswith("proxy_set_header X-Forwarded-Proto")]
    assert proto == ["proxy_set_header X-Forwarded-Proto $ct_forwarded_proto;"]
    block = re.search(
        r'map "\$ct_trusted_peer:\$http_x_forwarded_proto" \$ct_forwarded_proto \{(.*?)\}',
        CONF,
        re.S,
    )
    assert block is not None
    body = block.group(1)
    assert re.search(r'"~\^1:\(\?<proto>https\?\)\\z"\s+\$proto;', body)
    assert re.search(r"default\s+\$scheme;", body)


def test_css_files_locations_do_not_follow_foreign_symlinks() -> None:
    lines = _directives(CONF)
    roots = [i for i, line in enumerate(lines) if line == "root /var/lib/cssthema/css-files;"]
    assert roots
    for i in roots:
        assert lines[i + 1] == "disable_symlinks if_not_owner;", lines[i : i + 2]
