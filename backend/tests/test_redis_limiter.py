import json
import threading
import time
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.core import config as cfg_module
from app.services import redis_limiter
from app.services import ssrf as ssrf_module
from tests.conftest import register_and_auth


class _FakeAtomicRedis:
    """Thread-safe fake Redis implementing Lua eval fixed-window semantics."""

    def __init__(self):
        self._lock = threading.Lock()
        self._store: dict[str, tuple[int, float]] = {}

    def ping(self):
        return True

    def eval(self, script, numkeys, key, window_ms):
        assert numkeys == 1
        assert "INCR" in script and "PEXPIRE" in script
        now_ms = time.monotonic() * 1000.0
        with self._lock:
            count, exp_ms = self._store.get(key, (0, 0.0))
            if now_ms >= exp_ms:
                count = 0
                exp_ms = now_ms + float(window_ms)
            count += 1
            self._store[key] = (count, exp_ms)
            ttl_ms = max(0, int(exp_ms - now_ms))
            return [count, ttl_ms]


class _BrokenRedis:
    def ping(self):
        raise ConnectionError("Redis down")

    def eval(self, *args, **kwargs):
        raise ConnectionError("Redis down")


class _OkHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        pass

    def do_GET(self):
        data = json.dumps({"ok": True}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture()
def upstream_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _OkHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


def test_atomic_redis_lua_fixed_window():
    fake = _FakeAtomicRedis()
    redis_limiter.set_redis_client(fake)

    d1 = redis_limiter.check_rate_limit(key="rl:test", limit=2, window_seconds=60)
    d2 = redis_limiter.check_rate_limit(key="rl:test", limit=2, window_seconds=60)
    d3 = redis_limiter.check_rate_limit(key="rl:test", limit=2, window_seconds=60)

    assert d1.allowed and d1.remaining == 1 and d1.backend == "redis"
    assert d2.allowed and d2.remaining == 0 and d2.backend == "redis"
    assert not d3.allowed and d3.remaining == 0 and d3.retry_after_seconds >= 1


def test_redis_outage_policies(monkeypatch):
    redis_limiter.set_redis_client(_BrokenRedis())

    # 1. db_fallback keeps enforcing using DB count function
    monkeypatch.setattr(
        redis_limiter,
        "config",
        replace(cfg_module.config, REDIS_FAILURE_POLICY="db_fallback"),
    )
    d_ok = redis_limiter.check_rate_limit(key="k", limit=5, db_count_fn=lambda: 2)
    d_block = redis_limiter.check_rate_limit(key="k", limit=5, db_count_fn=lambda: 5)
    assert d_ok.allowed and d_ok.backend == "db_fallback" and d_ok.remaining == 2
    assert not d_block.allowed and d_block.backend == "db_fallback"

    # 2. fail_closed returns service_unavailable (503)
    monkeypatch.setattr(
        redis_limiter,
        "config",
        replace(cfg_module.config, REDIS_FAILURE_POLICY="fail_closed"),
    )
    d_closed = redis_limiter.check_rate_limit(key="k", limit=5, db_count_fn=lambda: 0)
    assert not d_closed.allowed and d_closed.service_unavailable is True and d_closed.backend == "fail_closed"

    # 3. fail_open explicitly allows when Redis is down
    monkeypatch.setattr(
        redis_limiter,
        "config",
        replace(cfg_module.config, REDIS_FAILURE_POLICY="fail_open"),
    )
    d_open = redis_limiter.check_rate_limit(key="k", limit=5, db_count_fn=lambda: 99)
    assert d_open.allowed and d_open.backend == "fail_open"


def test_per_api_rate_limit_enforced_with_redis(client, monkeypatch, upstream_url):
    monkeypatch.setattr(
        ssrf_module,
        "config",
        replace(
            cfg_module.config,
            ENVIRONMENT="test",
            GATEWAY_ALLOW_LOCAL_IN_DEV=True,
            GATEWAY_ALLOWED_LOCAL_HOSTS=("127.0.0.1",),
        ),
    )
    redis_limiter.set_redis_client(_FakeAtomicRedis())

    _, headers = register_and_auth(client, "ApiRL", "apirl@example.com")
    api = client.post(
        "/apis",
        json={"name": "Tight API", "base_url": upstream_url, "rate_limit_rpm": 2},
        headers=headers,
    ).json()

    r1 = client.get(f"/gateway/{api['id']}/ok", headers=headers)
    r2 = client.get(f"/gateway/{api['id']}/ok", headers=headers)
    r3 = client.get(f"/gateway/{api['id']}/ok", headers=headers)

    assert r1.status_code == 200 and r1.headers["x-ratelimit-backend"] == "redis"
    assert r2.status_code == 200 and r2.headers["x-ratelimit-remaining"] == "0"
    assert r3.status_code == 429 and r3.headers["retry-after"]


def test_login_brute_force_protection(client, monkeypatch):
    from app.routes import auth as auth_module

    monkeypatch.setattr(
        auth_module,
        "config",
        replace(cfg_module.config, LOGIN_RATE_LIMIT_PER_MINUTE=3),
    )
    register_and_auth(client, "Brute", "brute@example.com")

    for _ in range(3):
        r = client.post("/auth/login", json={"email": "brute@example.com", "password": "wrong"})
        assert r.status_code == 401

    blocked = client.post("/auth/login", json={"email": "brute@example.com", "password": "wrong"})
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1


def test_health_reports_honest_redis_status(client, monkeypatch):
    # Disabled when unset
    h_disabled = client.get("/health")
    assert h_disabled.status_code == 200
    assert h_disabled.json()["redis"] == "disabled"

    # OK when connected
    redis_limiter.set_redis_client(_FakeAtomicRedis())
    h_ok = client.get("/health")
    assert h_ok.status_code == 200
    assert h_ok.json()["redis"] == "ok"

    # 503 degraded when Redis down under fail_closed
    redis_limiter.set_redis_client(_BrokenRedis())
    from app import main as main_module

    monkeypatch.setattr(
        main_module,
        "config",
        replace(cfg_module.config, REDIS_FAILURE_POLICY="fail_closed"),
    )
    h_deg = client.get("/health")
    assert h_deg.status_code == 503
    assert h_deg.json()["redis"] == "unavailable"
    assert h_deg.json()["status"] == "degraded"
