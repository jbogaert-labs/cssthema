"""De aanmeldlimiet telt ook per adres van de verbinding, niet alleen per X-Forwarded-For."""

import re
from pathlib import Path

CONF = Path(__file__).resolve().parents[3] / "docker" / "nginx" / "conf.d" / "cssthema.conf"


def test_login_is_also_limited_per_connection_address() -> None:
    text = CONF.read_text(encoding="utf-8")
    peer_map = re.search(r'map "\$request_method:\$uri" \$ct_login_peer_key \{(.*?)\}', text, re.S)
    assert peer_map is not None
    for path in ("/api/v1/auth/login", "/api/v1/auth/mfa/confirm", "/api/v1/auth/password"):
        assert re.search(rf'"POST:{re.escape(path)}"\s+\$realip_remote_addr;', peer_map.group(1))
    assert "limit_req_zone $ct_login_peer_key zone=login_peer:" in text
    api = text.split("location /api/ {", 1)[1].split("\n    }", 1)[0]
    assert "limit_req zone=login burst=" in api
    assert "limit_req zone=login_peer burst=" in api
