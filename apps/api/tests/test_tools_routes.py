from __future__ import annotations

from kflow_api.services.api_keys import generate_api_key


def test_api_docs_available(client) -> None:
    res = client.get("/api/docs")
    assert res.status_code == 200
    spec = client.get("/api/openapi.json")
    assert spec.status_code == 200
    assert "/api/tools/ping" in spec.json()["paths"]


def test_tools_only_docs_and_openapi(client) -> None:
    docs = client.get("/api/tools/docs")
    assert docs.status_code == 200
    assert "/api/tools/openapi.json" in docs.text

    spec = client.get("/api/tools/openapi.json")
    assert spec.status_code == 200
    paths = spec.json()["paths"]
    assert "/api/tools/ping" in paths
    assert "/api/auth/login" not in paths
    assert "/api/admin/team" not in paths


def test_tool_ping_reports_authorization_status(client) -> None:
    unauth = client.post("/api/tools/ping", json={"message": "hello", "source": "kipps"})
    assert unauth.status_code == 200
    body = unauth.json()
    assert body["ok"] is True
    assert body["authorized"] is False
    assert body["echo"] == "hello"
    assert body["source"] == "kipps"

    with client.app.state.session_factory() as db:
        _, raw_token = generate_api_key(db, name="Kipps agent", created_by=None)

    auth = client.post(
        "/api/tools/ping",
        headers={"Authorization": f"Bearer {raw_token}"},
        json={"message": "check", "source": "kipps"},
    )
    assert auth.status_code == 200
    auth_body = auth.json()
    assert auth_body["ok"] is True
    assert auth_body["authorized"] is True
    assert auth_body["keyName"] == "Kipps agent"
    assert auth_body["echo"] == "check"
