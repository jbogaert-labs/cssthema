import logging
from collections.abc import AsyncIterator

import pytest
from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from cssthema import __version__
from cssthema.api.errors import ProblemError
from cssthema.config import Settings
from cssthema.main import create_app


@pytest.fixture
async def client(settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings)

    probe = APIRouter()

    @probe.get("/_probe/conflict")
    async def conflict() -> None:
        raise ProblemError(409, "slug_conflict", "Slug al in gebruik", detail="proxmox")

    @probe.get("/_probe/boom")
    async def boom() -> None:
        raise RuntimeError("kapot")

    @probe.get("/_probe/typed")
    async def typed(n: int) -> int:
        return n

    class Body(BaseModel):
        name: str

    @probe.post("/_probe/body")
    async def body(payload: Body) -> str:
        return payload.name

    app.include_router(probe)
    # Geen lifespan nodig voor deze tests: ze raken DB/Redis niet.
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def test_healthz(client: AsyncClient) -> None:
    response = await client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {}, "version": __version__}


async def test_healthz_hides_the_version_from_other_machines() -> None:
    app = create_app(Settings(_env_file=None, environment="test"))
    transport = ASGITransport(app=app, client=("198.51.100.7", 4000))
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        assert (await c.get("/healthz")).json()["version"] is None


async def test_request_id_is_generated_and_echoed(client: AsyncClient) -> None:
    generated = await client.get("/healthz")
    assert len(generated.headers["X-Request-ID"]) == 32

    echoed = await client.get("/healthz", headers={"X-Request-ID": "abc-123"})
    assert echoed.headers["X-Request-ID"] == "abc-123"


async def test_invalid_request_id_is_replaced(client: AsyncClient) -> None:
    response = await client.get("/healthz", headers={"X-Request-ID": "<script>"})
    assert response.headers["X-Request-ID"] != "<script>"


async def test_meta(client: AsyncClient) -> None:
    response = await client.get("/api/v1/meta")
    assert response.status_code == 200
    assert response.json()["name"] == "cssthema"
    assert response.json()["environment"] == "test"


async def test_domain_error_is_problem_details(client: AsyncClient) -> None:
    response = await client.get("/_probe/conflict", headers={"X-Request-ID": "req-1"})
    assert response.status_code == 409
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["code"] == "slug_conflict"
    assert body["type"] == "https://cssthema.dev/problems/slug-conflict"
    assert body["detail"] == "proxmox"
    assert body["instance"] == "/_probe/conflict"
    assert body["request_id"] == "req-1"


async def test_problem_responses_are_never_cached(client: AsyncClient) -> None:
    """An error must not end up in the nginx cache under the key of a real public file."""
    for path in ("/_probe/conflict", "/host/./app.example.test.css", "/bestaat-niet"):
        response = await client.get(path)
        assert response.status_code >= 400
        assert response.headers["cache-control"] == "no-store", path


async def test_not_found_is_problem_details(client: AsyncClient) -> None:
    response = await client.get("/bestaat-niet")
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


async def test_validation_error_is_problem_details(client: AsyncClient) -> None:
    response = await client.get("/_probe/typed", params={"n": "geen-getal"})
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"][0]["loc"] == ["query", "n"]


async def test_unhandled_error_hides_details(client: AsyncClient) -> None:
    response = await client.get("/_probe/boom")
    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    assert "kapot" not in response.text


async def test_unhandled_error_keeps_request_id_and_is_logged(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="cssthema.access")
    response = await client.get("/_probe/boom", headers={"X-Request-ID": "req-500"})
    assert response.headers["X-Request-ID"] == "req-500"
    assert response.json()["request_id"] == "req-500"
    access = [
        r.msg
        for r in caplog.records
        if r.name == "cssthema.access"
        and isinstance(r.msg, dict)
        and r.msg["path"] == "/_probe/boom"
    ]
    assert len(access) == 1
    assert access[0]["status"] == 500


async def test_method_not_allowed_keeps_allow_header(client: AsyncClient) -> None:
    response = await client.get("/_probe/body")
    assert response.status_code == 405
    assert response.json()["code"] == "method_not_allowed"
    assert response.headers["Allow"] == "POST"


async def test_unreadable_body_is_bad_request(client: AsyncClient) -> None:
    response = await client.post(
        "/_probe/body", content=b"{geen json", headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "bad_request"
    assert "errors" not in body


async def test_body_field_error_is_validation_error(client: AsyncClient) -> None:
    response = await client.post("/_probe/body", json={"naam": "x"})
    assert response.status_code == 422
    assert response.json()["errors"][0]["loc"] == ["body", "name"]


async def test_openapi_is_served_under_api_v1(client: AsyncClient) -> None:
    response = await client.get("/api/v1/openapi.json")
    assert response.status_code == 200
    operation_ids = {
        op["operationId"] for path in response.json()["paths"].values() for op in path.values()
    }
    assert {"health_live", "health_ready", "meta_get"} <= operation_ids


def test_version_is_the_same_everywhere() -> None:
    import json
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    pyproject = tomllib.loads((root / "backend/pyproject.toml").read_text())
    package = json.loads((root / "frontend/package.json").read_text())
    assert pyproject["project"]["version"] == __version__
    assert package["version"] == __version__
    assert f"## [{__version__}]" in (root / "CHANGELOG.md").read_text()


async def test_api_docs_are_off_in_production(settings: Settings) -> None:
    """CT-14: Swagger UI en ReDoc laden scripts van een CDN; niet op een productie-dashboard."""
    app = create_app(settings.model_copy(update={"environment": "production"}))
    paths = set(app.openapi()["paths"])  # het schema zelf blijft te maken (make openapi)
    assert "/api/v1/meta" in paths
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        for path in ("/api/docs", "/api/redoc", "/api/v1/openapi.json"):
            assert (await client.get(path)).status_code == 404, path


async def test_api_docs_can_be_switched_on_in_production(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"environment": "production", "api_docs": True}))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get("/api/v1/openapi.json")).status_code == 200


async def test_api_responses_are_not_stored(client: AsyncClient) -> None:
    response = await client.get("/api/v1/meta")
    assert response.headers["Cache-Control"] == "no-store"
    health = await client.get("/healthz")
    assert health.headers.get("Cache-Control") != "no-store"


def test_nginx_gives_api_responses_a_strict_csp() -> None:
    from pathlib import Path

    conf = (Path(__file__).parents[3] / "docker/nginx/conf.d/cssthema.conf").read_text()
    assert "map $upstream_http_content_security_policy $ct_api_csp {" in conf
    api = conf.split("location /api/ {", 1)[1].split("\n    }", 1)[0]
    assert "add_header Content-Security-Policy $ct_api_csp always;" in api
    assert "include /etc/nginx/snippets/security-headers.conf;" in api
