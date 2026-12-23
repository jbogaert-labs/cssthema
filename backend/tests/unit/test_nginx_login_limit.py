"""De aanmeldlimiet telt per adres dat de client niet zelf kan kiezen.

Het gedrag draait hier in een echte nginx als die er is (anders overgeslagen).
"""

import http.client
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from tests.unit.nginx_server import CONF, run_nginx

LOGIN = "/api/v1/auth/login"

Post = Callable[[str], int]


def test_login_limit_uses_the_established_address() -> None:
    text = CONF.read_text(encoding="utf-8")
    keys = re.search(r'map "\$request_method:\$uri" \$ct_login_limit_key \{(.*?)\}', text, re.S)
    assert keys is not None
    for path in (
        LOGIN,
        "/api/v1/auth/mfa/confirm",
        "/api/v1/auth/password",
        "/api/v1/auth/confirm",
    ):
        assert re.search(rf'"POST:{re.escape(path)}"\s+\$binary_remote_addr;', keys.group(1))
    api = text.split("location /api/ {", 1)[1].split("\n    }", 1)[0]
    assert "limit_req zone=login burst=" in api


@contextmanager
def _nginx(tmp_path: Path, **env: str) -> Iterator[Post]:
    with run_nginx(tmp_path, **env) as port:

        def post(forwarded_for: str) -> int:
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                connection.request("POST", LOGIN, headers={"X-Forwarded-For": forwarded_for})
                return connection.getresponse().status
            finally:
                connection.close()

        yield post


# Zonder api antwoordt nginx 502; boven de limiet 429.
def test_a_peer_in_a_network_cannot_choose_its_address(tmp_path: Path) -> None:
    with _nginx(tmp_path, TRUSTED_PROXIES="127.0.0.0/8") as post:
        codes = [post(f"192.0.2.{n}") for n in range(1, 21)]
    assert codes[0] == 502
    assert codes[-1] == 429


def test_clients_behind_the_proxy_are_counted_apart(tmp_path: Path) -> None:
    proxies = {"TRUSTED_PROXIES": "127.0.0.0/8", "REAL_IP_PROXIES": "127.0.0.1"}
    with _nginx(tmp_path, **proxies) as post:
        assert {post(f"192.0.2.{n}") for n in range(1, 21)} == {502}
        # Wat de client zelf vóór het adres van de proxy zet, telt niet.
        codes = [post(f"198.51.100.{n}, 192.0.2.200") for n in range(1, 21)]
    assert codes[0] == 502
    assert codes[-1] == 429
