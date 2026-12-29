import json
import threading
from dataclasses import replace
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.core import config as cfg_module
from app.core.security import hash_api_key
from app.database import utcnow
from app.models.api_key import APIKey
from app.models.log import Log
from app.services import ssrf as ssrf_module
from tests.conftest import register_and_auth


class _EchoHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        pass

    def do_GET(self):
        hdrs = {k.lower(): v for k, v in self.headers.items()}
        data = json.dumps({"path": self.path, "headers": hdrs}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture()
def upstream_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _EchoHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture()
def allow_local(monkeypatch):
    patched = replace(
        cfg_module.config,
        ENVIRONMENT="test",
        GATEWAY_ALLOW_LOCAL_IN_DEV=True,
        GATEWAY_ALLOWED_LOCAL_HOSTS=("127.0.0.1",),
    )
    monkeypatch.setattr(ssrf_module, "config", patched)


def test_api_key_crud_hashing_and_tenant_isolation(client, db_session, upstream_url):
    _, headers_a = register_and_auth(client, "User A", "ka@example.com")
    _, headers_b = register_and_auth(client, "User B", "kb@example.com")

    api_a = client.post(
        "/apis",
        json={"name": "Service A", "base_url": upstream_url},
        headers=headers_a,
    ).json()

    # User B cannot create a key for User A's API
    assert client.post(
        "/api-keys",
        json={"api_id": api_a["id"], "name": "Stolen", "rate_limit_rpm": 60},
        headers=headers_b,
    ).status_code == 404

    # User A creates two keys on the same API
    k1 = client.post(
        "/api-keys",
        json={"api_id": api_a["id"], "name": "Mobile", "rate_limit_rpm": 120, "expires_in_days": 30},
        headers=headers_a,
    )
    assert k1.status_code == 201
    k1_data = k1.json()
    raw1 = k1_data["raw_key"]
    assert raw1.startswith(k1_data["key_prefix"])
    assert "key_hash" not in k1_data

    k2 = client.post(
        "/api-keys",
        json={"api_id": api_a["id"], "name": "Backend", "rate_limit_rpm": 300},
        headers=headers_a,
    )
    assert k2.status_code == 201

    # DB stores ONLY SHA-256 hash
    stored = db_session.query(APIKey).filter(APIKey.id == k1_data["id"]).first()
    assert stored.key_hash == hash_api_key(raw1)
    assert stored.key_hash != raw1

    # Listings never return raw_key or key_hash
    listed = client.get("/api-keys", headers=headers_a).json()
    assert len(listed) == 2
    assert all("raw_key" not in item and "key_hash" not in item for item in listed)

    # User B cannot list, patch, rotate, or delete User A's keys
    assert client.get("/api-keys", headers=headers_b).json() == []
    assert client.patch(f"/api-keys/{k1_data['id']}", json={"name": "X"}, headers=headers_b).status_code == 404
    assert client.post(f"/api-keys/{k1_data['id']}/rotate", headers=headers_b).status_code == 404
    assert client.delete(f"/api-keys/{k1_data['id']}", headers=headers_b).status_code == 404


def test_gateway_api_key_auth_redaction_scoping_and_lifecycle(
    client, db_session, upstream_url, allow_local
):
    _, headers = register_and_auth(client, "KeyUser", "ku@example.com")
    api1 = client.post("/apis", json={"name": "API 1", "base_url": upstream_url}, headers=headers).json()
    api2 = client.post("/apis", json={"name": "API 2", "base_url": upstream_url}, headers=headers).json()

    created = client.post(
        "/api-keys",
        json={"api_id": api1["id"], "name": "Gateway Client", "rate_limit_rpm": 3},
        headers=headers,
    ).json()
    key_id = created["id"]
    raw_key = created["raw_key"]

    # Valid key succeeds, updates last_used_at, logs api_key_id, strips header upstream
    resp = client.get(f"/gateway/{api1['id']}/hello", headers={"X-API-Key": raw_key})
    assert resp.status_code == 200
    assert "x-api-key" not in resp.json()["headers"]
    assert resp.headers["x-ratelimit-limit"] == "3"
    assert resp.headers["x-ratelimit-remaining"] == "2"

    stored = db_session.query(APIKey).filter(APIKey.id == key_id).first()
    assert stored.last_used_at is not None

    log_row = db_session.query(Log).filter(Log.api_id == api1["id"]).first()
    assert log_row.api_key_id == key_id
    assert log_row.source == "gateway"

    # Valid key for API 1 is rejected on API 2 (403)
    assert client.get(f"/gateway/{api2['id']}/hello", headers={"X-API-Key": raw_key}).status_code == 403

    # Invalid key rejected (401)
    assert client.get(f"/gateway/{api1['id']}/hello", headers={"X-API-Key": "aps_invalid"}).status_code == 401

    # Per-key RPM limit (3 allowed, 4th blocked with 429)
    assert client.get(f"/gateway/{api1['id']}/hello", headers={"X-API-Key": raw_key}).status_code == 200
    assert client.get(f"/gateway/{api1['id']}/hello", headers={"X-API-Key": raw_key}).status_code == 200
    blocked = client.get(f"/gateway/{api1['id']}/hello", headers={"X-API-Key": raw_key})
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "60"

    # Revoking key rejects with 401
    client.patch(f"/api-keys/{key_id}", json={"is_active": False}, headers=headers)
    assert client.get(f"/gateway/{api1['id']}/hello", headers={"X-API-Key": raw_key}).status_code == 401

    # Rotating invalidates old key and enables new key
    rotated = client.post(f"/api-keys/{key_id}/rotate", headers=headers).json()
    new_key = rotated["raw_key"]
    assert new_key != raw_key
    assert client.get(f"/gateway/{api1['id']}/hello", headers={"X-API-Key": raw_key}).status_code == 401
    # Update limit higher so rotated key test passes cleanly
    client.patch(f"/api-keys/{key_id}", json={"rate_limit_rpm": 100}, headers=headers)
    assert client.get(f"/gateway/{api1['id']}/hello", headers={"X-API-Key": new_key}).status_code == 200

    # Expired key rejected with 401
    stored.expires_at = utcnow() - timedelta(minutes=1)
    db_session.commit()
    assert client.get(f"/gateway/{api1['id']}/hello", headers={"X-API-Key": new_key}).status_code == 401

    # Delete removes key
    assert client.delete(f"/api-keys/{key_id}", headers=headers).status_code == 204
    assert client.get(f"/gateway/{api1['id']}/hello", headers={"X-API-Key": new_key}).status_code == 401
