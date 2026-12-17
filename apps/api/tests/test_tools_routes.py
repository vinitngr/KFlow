from __future__ import annotations

from kflow_db import ApiKey, Organization

from kflow_api.services.api_keys import generate_api_key
from kflow_api.services.auth import hash_token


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
    assert body["organization"] is None
    assert body["echo"] == "hello"
    assert body["source"] == "kipps"


def test_tool_ping_reports_org_identity_and_observed_request(client) -> None:
    with client.app.state.session_factory() as db:
        _, raw_token = generate_api_key(db, name="Kipps agent", created_by=None)
        org_name = db.get(Organization, 1).name

    auth = client.post(
        "/api/tools/ping",
        headers={
            "Authorization": f"Bearer {raw_token}",
            "X-Phone-Number": "+919876543210",
            "X-Kipps-Conversation": "conv_123",
        },
        json={"message": "hi", "source": "kipps"},
    )
    assert auth.status_code == 200
    body = auth.json()
    assert body["ok"] is True
    assert body["authorized"] is True
    assert body["keyName"] == "Kipps agent"
    assert body["echo"] == "hi"
    # The org comes from the key's org_id in the DB, not a constant.
    assert body["organization"] == {"id": 1, "name": org_name}
    assert body["identity"] == {"phone": "+919876543210", "source": "header"}

    observed = body["observed"]
    # Discovery: custom Kipps headers show up verbatim; secrets never do.
    assert observed["headers"]["x-kipps-conversation"] == "conv_123"
    assert observed["headers"]["authorization"] == "[redacted]"
    assert observed["body"] == {"message": "hi", "source": "kipps"}


def test_tool_ping_org_follows_the_key_not_a_hardcoded_org(client) -> None:
    with client.app.state.session_factory() as db:
        db.add(Organization(id=2, name="Second Org"))
        db.add(
            ApiKey(
                name="other org key",
                prefix="kflow_live_ot",
                token_hash=hash_token("kflow_live_other"),
                org_id=2,
            )
        )
        db.commit()

    res = client.post("/api/tools/ping", headers={"X-API-Key": "kflow_live_other"}, json={})
    body = res.json()
    assert body["authorized"] is True
    assert body["organization"] == {"id": 2, "name": "Second Org"}


def test_tool_ping_ignores_unresolved_phone_placeholder_header(client) -> None:
    res = client.post(
        "/api/tools/ping",
        headers={"X-Phone-Number": "{{phone_number}}"},
        json={"message": "x", "source": "kipps"},
    )
    assert res.status_code == 200
    assert res.json()["identity"] == {"phone": None, "source": "none"}


def test_tool_ping_accepts_a_dev_query_phone(client) -> None:
    res = client.post("/api/tools/ping?phone=%2B919111222333", json={"message": "x", "source": "curl"})
    assert res.status_code == 200
    assert res.json()["identity"] == {"phone": "+919111222333", "source": "query"}


def test_tool_ping_accepts_a_dev_body_phone(client) -> None:
    res = client.post("/api/tools/ping", json={"message": "x", "source": "curl", "phone": "+919111222333"})
    assert res.status_code == 200
    assert res.json()["identity"] == {"phone": "+919111222333", "source": "body"}


def test_tool_ping_echoes_a_non_json_body(client) -> None:
    res = client.post(
        "/api/tools/ping",
        content=b"not json at all",
        headers={"content-type": "text/plain"},
    )
    assert res.status_code == 200
    observed = res.json()["observed"]
    assert observed["rawPreview"] == "not json at all"
    assert observed["body"] is None
