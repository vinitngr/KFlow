from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from kflow_api.bootstrap import create_app
from kflow_api.config import Settings


def test_inbound_request_id_is_echoed(client: TestClient) -> None:
    response = client.get("/api/admin/health", headers={"x-request-id": "req_fixed_42"})
    assert response.status_code == 401
    assert response.headers["x-request-id"] == "req_fixed_42"
    assert response.json()["error"]["requestId"] == "req_fixed_42"


def test_missing_request_id_is_generated(client: TestClient) -> None:
    response = client.get("/health")
    request_id = response.headers["x-request-id"]
    assert request_id.startswith("req_")
    assert len(request_id) > len("req_")


def test_security_headers_are_set(client: TestClient) -> None:
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/definitely/not/here")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_unhandled_exception_returns_internal_error_envelope() -> None:
    settings = Settings(
        env="test",
        database_url="sqlite://",
        bootstrap_email="",
        bootstrap_password="",
    )
    app = create_app(settings)

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("exploded")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/boom")
        assert response.status_code == 500
        body = response.json()
        assert body["ok"] is False
        assert body["error"]["code"] == "INTERNAL_ERROR"
        # The real cause stays server-side.
        assert "exploded" not in body["error"]["message"]


@pytest.mark.parametrize(
    ("status_code", "expected_code"),
    [(400, "BAD_REQUEST"), (401, "UNAUTHORIZED"), (403, "FORBIDDEN"), (409, "CONFLICT")],
)
def test_http_exception_maps_to_stable_codes(client: TestClient, status_code: int, expected_code: str) -> None:
    from fastapi import APIRouter

    # Register a throwaway route on the app to exercise the mapping.
    router = APIRouter()

    @router.get(f"/api/test/status/{status_code}")
    def fail() -> None:
        from fastapi import HTTPException

        raise HTTPException(status_code=status_code, detail="nope")

    client.app.include_router(router)
    response = client.get(f"/api/test/status/{status_code}")
    assert response.status_code == status_code
    assert response.json()["error"]["code"] == expected_code
