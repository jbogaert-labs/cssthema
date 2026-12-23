"""Runs the nginx configuration of the project in a real nginx (skipped without one)."""

import os
import shutil
import socket
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

DOCKER = Path(__file__).resolve().parents[3] / "docker" / "nginx"
CONF = DOCKER / "conf.d" / "cssthema.conf"
SCRIPTS = DOCKER / "entrypoint"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@contextmanager
def run_nginx(tmp_path: Path, *, html: Path | None = None, **env: str) -> Iterator[int]:
    """The real site configuration in a real nginx, without an api; gives the port."""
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
        .replace("root /usr/share/nginx/html;", f"root {html or tmp_path};")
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
    # As root, the workers would run as `nobody`, who may not read the folder of the test.
    user = "user root; " if os.geteuid() == 0 else ""
    (tmp_path / "nginx.conf").write_text(
        f"daemon off; {user}pid {tmp_path}/pid; error_log {tmp_path}/error.log; events {{}}\n"
        f"http {{ {temp} include {tmp_path}/conf.d/*.conf;\n"
        f"access_log {tmp_path}/access.log cssthema; }}\n",
        encoding="utf-8",
    )
    process = subprocess.Popen(  # noqa: S603
        [binary, "-p", str(tmp_path), "-c", str(tmp_path / "nginx.conf")],
        stderr=subprocess.PIPE,
        text=True,
    )

    try:
        for _ in range(50):
            if process.poll() is not None:
                assert process.stderr is not None
                pytest.fail(process.stderr.read())
            with socket.socket() as sock:
                if sock.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.1)
        yield port
    finally:
        process.terminate()
        process.wait(timeout=10)
