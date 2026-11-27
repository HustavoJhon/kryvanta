from pathlib import Path

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from kryvanta.api.app import create_app
from kryvanta.config import Settings
from kryvanta.errors import NotFoundError


def make_client(**overrides: object) -> TestClient:
    app = create_app(Settings(**overrides))  # type: ignore[arg-type]
    router = APIRouter()

    @router.get("/api/_boom/app")
    def boom_app() -> None:
        raise NotFoundError("missing thing", details={"id": 1})

    @router.get("/api/_boom/crash")
    def boom_crash() -> None:
        raise RuntimeError("secret internals")

    @router.get("/api/_boom/typed")
    def boom_typed(n: int) -> int:
        return n

    app.include_router(router)
    return TestClient(app, raise_server_exceptions=False)


def test_health() -> None:
    r = make_client().get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["data_dir_configured"] is False
    assert "x-request-id" in r.headers


def test_health_with_data_dir(tmp_path: Path) -> None:
    body = make_client(data_dir=tmp_path).get("/api/health").json()
    assert body["data_dir_configured"] is True
    assert body["data_dir_available"] is True


def test_request_id_propagates() -> None:
    r = make_client().get("/api/health", headers={"x-request-id": "abc"})
    assert r.headers["x-request-id"] == "abc"


@pytest.mark.parametrize(
    ("path", "status", "code"),
    [
        ("/api/_boom/app", 404, "not_found"),
        ("/api/_boom/crash", 500, "internal_error"),
        ("/api/_boom/typed?n=x", 422, "validation_error"),
        ("/api/does-not-exist", 404, "not_found"),
    ],
)
def test_error_envelope(path: str, status: int, code: str) -> None:
    r = make_client().get(path, headers={"x-request-id": "rid"})
    assert r.status_code == status
    err = r.json()["error"]
    assert err["code"] == code
    assert err["request_id"] == "rid"
    assert "secret internals" not in r.text


def test_cors_allows_frontend() -> None:
    r = make_client().options(
        "/api/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
