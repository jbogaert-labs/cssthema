"""De aanmeldlimiet telt per adres dat de client niet zelf kan kiezen.

Het gedrag draait hier in een echte nginx als die er is (anders overgeslagen).
"""

import http.client
import os
import re
import shutil
import socket
import subprocess
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

DOCKER = Path(__file__).resolve().parents[3] / "docker" / "nginx"
CONF = DOCKER / "conf.d" / "cssthema.conf"
SCRIPTS = DOCKER / "entrypoint"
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


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@contextmanager
def _nginx(tmp_path: Path, **env: str) -> Iterator[Post]:
    binary = shutil.which("nginx", path=os.environ.get("PATH", "") + ":/usr/sbin")
    if binary is None:
        pytest.skip("nginx is niet geïnstalleerd")
    port, refresh = _free_port(), _free_port()
    (tmp_path / "conf.d").mkdir()
    for script, variable, name in (
        ("40-cssthema-real-ip.sh", "CSSTHEMA_REAL_IP_CONF", "00-real-ip.conf"),
        ("41-cssthema-dashboard-host.sh", "CSSTHEMA_DASHBOARD_HOST_CONF", "01-host.conf"),
    ):
        subprocess.run(  # noqa: S603
            ["/bin/sh", str(SCRIPTS / script)],
            env={
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                variable: str(tmp_path / "conf.d" / name),
                **env,
            },
            check=True,
        )
    site = (
        CONF.read_text(encoding="utf-8")
        .replace("server api:8000 resolve;", "server 127.0.0.1:1;")
        .replace("include /etc/nginx/snippets/", f"include {DOCKER}/snippets/")
        .replace("listen 80 default_server;", f"listen 127.0.0.1:{port} default_server;")
        .replace("listen 8081;", f"listen 127.0.0.1:{refresh};")
        .replace("/var/cache/nginx/css", str(tmp_path / "cache"))
    )
    (tmp_path / "conf.d" / "cssthema.conf").write_text(site, encoding="utf-8")
    temp = "".join(
        f"{kind}_temp_path {tmp_path}/{kind};"
        for kind in ("client_body", "proxy", "fastcgi", "uwsgi", "scgi")
    )
    (tmp_path / "nginx.conf").write_text(
        f"daemon off; pid {tmp_path}/pid; error_log {tmp_path}/error.log; events {{}}\n"
        f"http {{ access_log off; {temp} include {tmp_path}/conf.d/*.conf; }}\n",
        encoding="utf-8",
    )
    process = subprocess.Popen(  # noqa: S603
        [binary, "-p", str(tmp_path), "-c", str(tmp_path / "nginx.conf")],
        stderr=subprocess.PIPE,
        text=True,
    )

    def post(forwarded_for: str) -> int:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.request("POST", LOGIN, headers={"X-Forwarded-For": forwarded_for})
            return connection.getresponse().status
        finally:
            connection.close()

    try:
        for _ in range(50):
            if process.poll() is not None:
                assert process.stderr is not None
                pytest.fail(process.stderr.read())
            with socket.socket() as sock:
                if sock.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.1)
        yield post
    finally:
        process.terminate()
        process.wait(timeout=10)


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
