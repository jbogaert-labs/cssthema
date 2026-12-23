"""What nginx itself answers: errors, caching of build files, log lines, limits."""

import gzip
import http.client
import json
import re
from pathlib import Path

import pytest

from tests.unit.nginx_server import CONF, run_nginx

ENV = {"TRUSTED_PROXIES": "127.0.0.1", "DASHBOARD_HOST": "dash.example.com"}
TEXT = CONF.read_text(encoding="utf-8")


def _request(
    port: int, path: str, *, method: str = "GET", host: str = "dash.example.com", **headers: str
) -> tuple[http.client.HTTPResponse, bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        named = {name.replace("_", "-"): value for name, value in headers.items()}
        connection.request(method, path, headers={"Host": host, **named})
        response = connection.getresponse()
        return response, response.read()
    finally:
        connection.close()


@pytest.mark.parametrize(
    ("language", "expected", "title"),
    [
        ("en", "en", "The server is not answering"),
        ("fr, en;q=0.8, nl;q=0.5", "en", "The server is not answering"),
        ("nl-BE,nl;q=0.9,en;q=0.8", "nl", "De server antwoordt niet"),
        ("", "nl", "De server antwoordt niet"),
    ],
)
def test_an_api_that_does_not_answer_gives_a_problem(
    tmp_path: Path, language: str, expected: str, title: str
) -> None:
    with run_nginx(tmp_path, **ENV) as port:
        response, body = _request(port, "/api/v1/themes", Accept_Language=language)
    problem = json.loads(body)
    assert response.status == problem["status"] == 502
    assert response.headers["Content-Type"] == "application/problem+json"
    assert response.headers["Content-Language"] == expected
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Retry-After"] == "5"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert problem["title"] == title
    assert problem["request_id"]


def test_above_the_limit_the_answer_says_when_to_try_again(tmp_path: Path) -> None:
    with run_nginx(tmp_path, **ENV) as port:
        for _ in range(15):
            response, body = _request(
                port, "/api/v1/auth/login", method="POST", Accept_Language="en"
            )
    assert response.status == 429
    assert response.headers["Retry-After"] == "6"
    assert json.loads(body)["code"] == "rate_limited"
    assert json.loads(body)["title"] == "Too many requests"


@pytest.mark.parametrize(("language", "title"), [("en", "Not found"), ("nl", "Niet gevonden")])
def test_refusals_follow_the_language(tmp_path: Path, language: str, title: str) -> None:
    with run_nginx(tmp_path, **ENV) as port:
        response, body = _request(
            port, "/api/v1/themes", host="css.example.com", Accept_Language=language
        )
    assert response.status == 404
    assert json.loads(body)["title"] == title


@pytest.mark.parametrize("kind", ["write_denied", "read_denied"])
def test_the_refusal_of_a_foreign_address_is_valid_json_in_both_languages(kind: str) -> None:
    block = re.search(rf"map \$ct_lang \$ct_text_{kind} \{{(.*?)\n\}}", TEXT, re.S)
    assert block is not None
    texts = re.findall(r"^\s+(en|default)\s+'(.*)';$", block.group(1), re.M)
    assert [language for language, _ in texts] == ["en", "default"]
    for _, text in texts:
        assert json.loads(f"{{{text}}}")["code"] == "proxy_required"
    assert f'$ct_text_{kind},"seen_address"' in TEXT


def test_only_existing_build_files_are_kept(tmp_path: Path) -> None:
    html = tmp_path / "html"
    (html / "assets").mkdir(parents=True)
    script = b"console.log(1);" * 100
    (html / "assets/index-abc.js").write_bytes(script)
    (html / "assets/index-abc.js.gz").write_bytes(gzip.compress(script))
    with run_nginx(tmp_path, html=html, **ENV) as port:
        found, _ = _request(port, "/assets/index-abc.js")
        packed, body = _request(port, "/assets/index-abc.js", Accept_Encoding="gzip")
        missing, _ = _request(port, "/assets/index-old.js")
    assert found.headers["Cache-Control"] == "public, max-age=31536000, immutable"
    assert "Content-Encoding" not in found.headers
    assert packed.headers["Content-Encoding"] == "gzip"
    assert packed.headers["Vary"] == "Accept-Encoding"
    assert body == (html / "assets/index-abc.js.gz").read_bytes()
    assert missing.status == 404
    assert missing.headers["Cache-Control"] == "no-store"


def test_the_log_has_no_query_of_the_sign_in_callback(tmp_path: Path) -> None:
    with run_nginx(tmp_path, **ENV) as port:
        _request(port, "/api/v1/auth/oidc/callback?code=one-time&state=xyz")
        _request(port, "/api/v1/themes?q=dark")
    log = (tmp_path / "access.log").read_text(encoding="utf-8")
    assert '"GET /api/v1/auth/oidc/callback HTTP/1.1"' in log
    assert '"GET /api/v1/themes?q=dark HTTP/1.1"' in log
    assert "one-time" not in log
    docker = (CONF.parents[1] / "nginx.conf").read_text(encoding="utf-8")
    assert '"uri":"$ct_log_uri"' in docker
    install = (CONF.parents[3] / "deploy/debian/install.sh").read_text(encoding="utf-8")
    assert "access_log /var/log/nginx/access.log cssthema;" in install


def test_every_public_location_to_the_api_has_a_limit_and_a_short_connect_timeout() -> None:
    public = TEXT.split("listen 8081;", 1)[0]
    blocks = re.findall(r"\n    location ([^\n]+) \{\n(.*?)\n    \}", public, re.S)
    checked = [name for name, body in blocks if "proxy_pass" in body and name != "/api/"]
    assert len(checked) == 5, checked
    for name, body in blocks:
        if name not in checked:
            continue
        assert "proxy_connect_timeout 2s;" in body, name
        # The named one is only reached through a location that has the limit.
        assert name.startswith("@") or "limit_req zone=public_css" in body, name


def test_a_host_that_gets_its_own_binding_shows_it_within_a_minute() -> None:
    block = re.search(
        r'map "\$status \$upstream_http_cache_control" \$ct_browser_cache_control \{(.*?)\n\}',
        TEXT,
        re.S,
    )
    assert block is not None
    values = dict(re.findall(r'"~\^(\S+) \.\*stale-while-revalidate"\s+"([^"]+)"', block.group(1)))
    assert values["(?:200|304)"].startswith("public, no-cache")
    assert values["302"] == "public, max-age=60, stale-if-error=86400"


def test_idle_connections_close_before_the_api_does() -> None:
    upstream = TEXT.split("upstream cssthema_api {", 1)[1].split("\n}", 1)[0]
    found = re.search(r"keepalive_timeout (\d+)s;", upstream)
    assert found is not None
    assert int(found.group(1)) < 5  # uvicorn: --timeout-keep-alive 5
