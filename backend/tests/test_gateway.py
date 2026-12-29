import json
import threading
import time
from dataclasses import replace
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.core import config as cfg_module
from app.database import utcnow
from app.models.health_check import HealthCheck
from app.models.log import Log
from app.services import ssrf as ssrf_module
from tests.conftest import register_and_auth


class _MockUpstreamHandler(BaseHTTPRequestHandler):
    received_headers = {}
    last_body = b""
    last_path = ""
    last_method = ""

    def log_message(self, format, *args):  # noqa: A002
        pass

    def _capture(self):
        length = int(self.headers.get("Content-Length", "0"))
        _MockUpstreamHandler.last_body = self.rfile.read(length) if length > 0 else b""
        _MockUpstreamHandler.received_headers = {k.lower(): v for k, v in self.headers.items()}
        _MockUpstreamHandler.last_path = self.path
        _MockUpstreamHandler.last_method = self.command

    def _send_json(self, status: int, payload: dict):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._capture()
        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
        elif self.path.startswith("/echo"):
            self._send_json(200, {"method": "GET", "path": self.path, "headers": self.received_headers})
        elif self.path == "/slow":
            time.sleep(0.12)
            self._send_json(200, {"slow": True})
        elif self.path == "/fail":
            self._send_json(500, {"error": "boom"})
        elif self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
            self.end_headers()
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        self._capture()
        self._send_json(201, {"method": "POST", "path": self.path, "body": self.last_body.decode("utf-8")})

    def do_PUT(self):
        self._capture()
        self._send_json(200, {"method": "PUT", "path": self.path})

    def do_PATCH(self):
        self._capture()
        self._send_json(200, {"method": "PATCH", "path": self.path})

    def do_DELETE(self):
        self._capture()
        self.send_response(204)
        self.end_headers()


@pytest.fixture()
def upstream_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MockUpstreamHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture()
def allow_local_gateway(monkeypatch):
    patched = replace(
        cfg_module.config,
        ENVIRONMENT="test",
        GATEWAY_ALLOW_LOCAL_IN_DEV=True,
        GATEWAY_ALLOWED_LOCAL_HOSTS=("127.0.0.1", "localhost"),
    )
    monkeypatch.setattr(ssrf_module, "config", patched)


def test_gateway_proxies_all_methods_redacts_secrets_and_logs_real_metrics(
    client, db_session, upstream_server, allow_local_gateway
):
    _, headers = register_and_auth(client, "GWUser", "gw@example.com")
    api = client.post(
        "/apis",
        json={"name": "Sample Upstream", "base_url": upstream_server},
        headers=headers,
    ).json()
    api_id = api["id"]

    # GET with query string — must NOT leak Authorization, Cookie, or X-Auth-Token to upstream!
    req_headers = {**headers, "Cookie": "session=secret", "X-Auth-Token": "should-not-leak", "X-Custom": "hello"}
    r_get = client.get(f"/gateway/{api_id}/echo?foo=bar", headers=req_headers)
    assert r_get.status_code == 200
    body = r_get.json()
    assert body["path"] == "/echo?foo=bar"
    assert "authorization" not in body["headers"]
    assert "cookie" not in body["headers"]
    assert "x-auth-token" not in body["headers"]
    assert body["headers"].get("x-custom") == "hello"
    assert "x-gateway-latency-ms" in r_get.headers

    # POST / PUT / PATCH / DELETE
    r_post = client.post(f"/gateway/{api_id}/items", json={"a": 1}, headers=headers)
    assert r_post.status_code == 201
    assert json.loads(r_post.json()["body"]) == {"a": 1}

    assert client.put(f"/gateway/{api_id}/items/1", headers=headers).status_code == 200
    assert client.patch(f"/gateway/{api_id}/items/1", headers=headers).status_code == 200
    assert client.delete(f"/gateway/{api_id}/items/1", headers=headers).status_code == 204

    # Real latency measurement on /slow (~120ms sleep -> must measure >= 90ms)
    r_slow = client.get(f"/gateway/{api_id}/slow", headers=headers)
    assert r_slow.status_code == 200
    slow_ms = int(r_slow.headers["x-gateway-latency-ms"])
    assert slow_ms >= 90

    # Real HTTP 500 preserved & logged
    r_fail = client.get(f"/gateway/{api_id}/fail", headers=headers)
    assert r_fail.status_code == 500

    # Redirect NOT followed (prevents redirect-based SSRF to metadata IP!)
    r_redir = client.get(f"/gateway/{api_id}/redirect", headers=headers, follow_redirects=False)
    assert r_redir.status_code == 302

    # Verify real gateway logs persisted cleanly in DB
    logs = db_session.query(Log).filter(Log.api_id == api_id).all()
    assert len(logs) == 8
    assert all(l.source == "gateway" for l in logs)
    assert all(l.is_simulated is False for l in logs)
    assert any(l.status_code == 500 for l in logs)
    assert any(l.endpoint == "/slow" and l.response_time >= 90 for l in logs)


def test_gateway_tenant_isolation_and_auth(client, upstream_server, allow_local_gateway):
    _, headers_a = register_and_auth(client, "Owner", "owner@example.com")
    _, headers_b = register_and_auth(client, "Other", "other@example.com")

    api_id = client.post(
        "/apis",
        json={"name": "Private API", "base_url": upstream_server},
        headers=headers_a,
    ).json()["id"]

    # Unauthenticated -> 401
    assert client.get(f"/gateway/{api_id}/echo").status_code == 401
    # Wrong tenant -> 404
    assert client.get(f"/gateway/{api_id}/echo", headers=headers_b).status_code == 404
    assert client.post(f"/apis/{api_id}/health-check", headers=headers_b).status_code == 404
    assert client.get(f"/apis/{api_id}/health-checks", headers=headers_b).status_code == 404


def test_gateway_blocks_ssrf_and_handles_unreachable_upstream(client, monkeypatch):
    # Disallow local targets
    patched = replace(
        cfg_module.config,
        ENVIRONMENT="test",
        GATEWAY_ALLOW_LOCAL_IN_DEV=False,
        GATEWAY_ALLOWED_LOCAL_HOSTS=(),
    )
    monkeypatch.setattr(ssrf_module, "config", patched)

    _, headers = register_and_auth(client, "SSRFUser", "ssrf@example.com")
    meta_api_id = client.post(
        "/apis",
        json={"name": "Meta", "base_url": "http://169.254.169.254"},
        headers=headers,
    ).json()["id"]

    blocked = client.get(f"/gateway/{meta_api_id}/latest/meta-data", headers=headers)
    assert blocked.status_code == 403

    # Now allow local, point at closed port -> clean 502 error (no stack trace)
    patched_local = replace(
        cfg_module.config,
        ENVIRONMENT="test",
        GATEWAY_ALLOW_LOCAL_IN_DEV=True,
        GATEWAY_ALLOWED_LOCAL_HOSTS=("127.0.0.1",),
    )
    monkeypatch.setattr(ssrf_module, "config", patched_local)
    dead_api_id = client.post(
        "/apis",
        json={"name": "Dead", "base_url": "http://127.0.0.1:1", "timeout_seconds": 1.0},
        headers=headers,
    ).json()["id"]

    resp = client.get(f"/gateway/{dead_api_id}/ping", headers=headers)
    # Windows may return 504 on 1s TCP connect retry; POSIX returns 502 immediately
    assert resp.status_code in {502, 504}
    assert any(msg in resp.json()["detail"] for msg in ("Failed to connect", "timed out"))


def test_gateway_returns_504_on_upstream_timeout(
    client, db_session, upstream_server, allow_local_gateway
):
    _, headers = register_and_auth(client, "TOUser", "timeout@example.com")
    api_id = client.post(
        "/apis",
        json={"name": "Slow Timeout API", "base_url": upstream_server, "timeout_seconds": 0.05},
        headers=headers,
    ).json()["id"]

    resp = client.get(f"/gateway/{api_id}/slow", headers=headers)
    assert resp.status_code == 504
    assert "timed out" in resp.json()["detail"]

    log = db_session.query(Log).filter(Log.api_id == api_id).first()
    assert log is not None
    assert log.status_code == 504
    assert log.source == "gateway"


def test_gateway_rate_limits_before_forwarding(client, db_session, upstream_server, allow_local_gateway):
    _, headers = register_and_auth(client, "RateUser", "rate@example.com")
    api_id = client.post(
        "/apis",
        json={"name": "Limited API", "base_url": upstream_server},
        headers=headers,
    ).json()["id"]
    client.put("/settings", json={"alert_threshold": 20}, headers=headers)

    now = utcnow()
    for i in range(12):
        db_session.add(
            Log(
                api_id=api_id,
                endpoint="/echo",
                method="GET",
                status_code=200,
                response_time=5,
                ip_address="testclient",
                region="Gateway",
                is_simulated=False,
                source="gateway",
                timestamp=now - timedelta(seconds=2 + i * 0.2),
            )
        )
    db_session.commit()

    _MockUpstreamHandler.last_path = "NOT_CALLED"
    blocked = client.get(f"/gateway/{api_id}/echo", headers=headers)
    assert blocked.status_code == 429
    # Confirmed blocked BEFORE hitting upstream!
    assert _MockUpstreamHandler.last_path == "NOT_CALLED"


def test_health_check_stored_separately_from_traffic_logs(
    client, db_session, upstream_server, allow_local_gateway
):
    _, headers = register_and_auth(client, "HCUser", "hc@example.com")
    api_id = client.post(
        "/apis",
        json={"name": "Healthy API", "base_url": upstream_server, "health_check_path": "/health"},
        headers=headers,
    ).json()["id"]

    probe = client.post(f"/apis/{api_id}/health-check", headers=headers)
    assert probe.status_code == 201
    assert probe.json()["is_healthy"] is True
    assert probe.json()["status_code"] == 200

    history = client.get(f"/apis/{api_id}/health-checks", headers=headers).json()
    assert history["total_checks"] == 1
    assert history["availability_percent"] == 100.0

    # Traffic logs must remain EMPTY (health probes never pollute traffic logs!)
    assert db_session.query(Log).filter(Log.api_id == api_id).count() == 0
    assert db_session.query(HealthCheck).filter(HealthCheck.api_id == api_id).count() == 1
