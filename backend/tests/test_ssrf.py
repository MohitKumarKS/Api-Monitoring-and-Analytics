import pytest

from app.core import config as cfg_module
from app.services.ssrf import (
    SSRFBlockedError,
    build_upstream_url,
    redact_headers,
    validate_upstream_url,
)


def _patch_ssrf_config(monkeypatch, *, environment="test", allow_local=False, local_hosts=()):
    # AppConfig is frozen dataclass; patch module-level reference in ssrf.py
    from dataclasses import replace
    from app.services import ssrf as ssrf_module

    patched = replace(
        cfg_module.config,
        ENVIRONMENT=environment,
        GATEWAY_ALLOW_LOCAL_IN_DEV=allow_local,
        GATEWAY_ALLOWED_LOCAL_HOSTS=tuple(local_hosts),
    )
    monkeypatch.setattr(ssrf_module, "config", patched)


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ftp://example.com/data",
        "http://user:pass@example.com/api",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://100.100.100.200/latest/",
        "http://10.0.0.1/internal",
        "http://192.168.1.50/admin",
        "http://172.16.0.10/secret",
        "http://0.0.0.0:8000/",
        "http://[::ffff:169.254.169.254]/",
    ],
)
def test_ssrf_blocks_dangerous_urls_even_in_dev(monkeypatch, bad_url):
    _patch_ssrf_config(
        monkeypatch,
        environment="development",
        allow_local=True,
        local_hosts=("localhost", "127.0.0.1"),
    )
    with pytest.raises(SSRFBlockedError):
        validate_upstream_url(bad_url)


def test_ssrf_blocks_loopback_by_default(monkeypatch):
    _patch_ssrf_config(monkeypatch, environment="development", allow_local=False, local_hosts=())
    with pytest.raises(SSRFBlockedError):
        validate_upstream_url("http://127.0.0.1:8001/users")


def test_ssrf_allows_loopback_only_when_explicitly_allowlisted_in_dev(monkeypatch):
    _patch_ssrf_config(
        monkeypatch,
        environment="development",
        allow_local=True,
        local_hosts=("127.0.0.1",),
    )
    scheme, host, port, pinned_ip = validate_upstream_url("http://127.0.0.1:8001/users")
    assert scheme == "http"
    assert host == "127.0.0.1"
    assert port == 8001
    assert pinned_ip == "127.0.0.1"


def test_ssrf_always_blocks_loopback_in_production(monkeypatch):
    _patch_ssrf_config(
        monkeypatch,
        environment="production",
        allow_local=True,
        local_hosts=("127.0.0.1", "localhost"),
    )
    with pytest.raises(SSRFBlockedError):
        validate_upstream_url("http://127.0.0.1:8001/users")


@pytest.mark.parametrize(
    "subpath",
    [
        "../admin",
        "users/../../etc/passwd",
        "//evil.com/path",
        "http://evil.com/path",
        "users\\secret",
    ],
)
def test_build_upstream_url_blocks_traversal_and_host_override(subpath):
    with pytest.raises(SSRFBlockedError):
        build_upstream_url("http://127.0.0.1:8001", subpath)


def test_build_upstream_url_joins_cleanly():
    assert build_upstream_url("http://127.0.0.1:8001/v1/", "users/42") == "http://127.0.0.1:8001/v1/users/42"
    assert build_upstream_url("http://127.0.0.1:8001", "") == "http://127.0.0.1:8001/"


def test_redact_headers_masks_sensitive_values():
    redacted = redact_headers({
        "Authorization": "Bearer super-secret-jwt",
        "X-API-Key": "aps_live_secret",
        "Cookie": "session=abc",
        "Content-Type": "application/json",
    })
    assert redacted["Authorization"] == "[REDACTED]"
    assert redacted["X-API-Key"] == "[REDACTED]"
    assert redacted["Cookie"] == "[REDACTED]"
    assert redacted["Content-Type"] == "application/json"
