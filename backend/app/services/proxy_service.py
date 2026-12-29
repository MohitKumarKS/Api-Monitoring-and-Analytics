"""
Async HTTPX reverse-proxy forwarding and health-check probing with real
monotonic latency measurement, SSRF validation, and header sanitization.
"""
import time
from dataclasses import dataclass
from typing import Mapping, Optional
from urllib.parse import urlsplit, urlunsplit

import httpx

from app.services.ssrf import (
    SENSITIVE_HEADER_NAMES,
    SSRFBlockedError,
    build_upstream_url,
    validate_upstream_url,
)

# Hop-by-hop headers (RFC 9110 §7.6.1) + headers we must control/strip
_HOP_BY_HOP_HEADERS = frozenset({
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
    "accept-encoding",
})

_STRIP_FORWARD_REQUEST_HEADERS = _HOP_BY_HOP_HEADERS | SENSITIVE_HEADER_NAMES
_STRIP_FORWARD_RESPONSE_HEADERS = _HOP_BY_HOP_HEADERS | frozenset({"set-cookie"})


@dataclass(frozen=True)
class ProxyResult:
    status_code: int
    body: bytes
    headers: dict[str, str]
    elapsed_ms: int
    upstream_path: str
    error_detail: Optional[str] = None


@dataclass(frozen=True)
class HealthCheckResult:
    is_healthy: bool
    status_code: Optional[int]
    response_time_ms: int
    target_url: str
    error_message: Optional[str] = None


def _filter_request_headers(raw_headers: Mapping[str, str]) -> dict[str, str]:
    return {
        k: v
        for k, v in raw_headers.items()
        if k.lower() not in _STRIP_FORWARD_REQUEST_HEADERS
    }


def _filter_response_headers(raw_headers: Mapping[str, str]) -> dict[str, str]:
    return {
        k: v
        for k, v in raw_headers.items()
        if k.lower() not in _STRIP_FORWARD_RESPONSE_HEADERS
    }


def _pin_http_url(url: str, pinned_ip: str) -> tuple[str, Optional[str]]:
    """
    For plain HTTP requests, pin the validated IP directly to eliminate DNS
    rebinding TOCTOU while keeping the original Host header.
    For HTTPS, preserve the original hostname so TLS certificate & SNI checks stay intact.
    """
    parts = urlsplit(url)
    if parts.scheme.lower() != "http":
        return url, None

    ip_host = f"[{pinned_ip}]" if ":" in pinned_ip else pinned_ip
    netloc = f"{ip_host}:{parts.port}" if parts.port else ip_host
    pinned = urlunsplit((parts.scheme, netloc, parts.path, parts.query, ""))
    return pinned, parts.netloc


async def forward_request(
    *,
    method: str,
    base_url: str,
    subpath: str,
    query_params: Mapping[str, str] | None = None,
    headers: Mapping[str, str] | None = None,
    body: bytes | None = None,
    timeout_seconds: float = 10.0,
) -> ProxyResult:
    """
    Forward a request to a registered upstream API safely and measure real
    end-to-end duration using time.perf_counter().

    Raises SSRFBlockedError if URL validation fails.
    """
    target_url = build_upstream_url(base_url, subpath)
    _, _, _, pinned_ip = validate_upstream_url(target_url)
    upstream_path = urlsplit(target_url).path or "/"

    connect_url, host_override = _pin_http_url(target_url, pinned_ip)
    fwd_headers = _filter_request_headers(headers or {})
    if host_override:
        fwd_headers["Host"] = host_override

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(
            timeout=timeout_seconds,
            follow_redirects=False,  # Prevent redirect-based SSRF
        ) as client:
            resp = await client.request(
                method=method.upper(),
                url=connect_url,
                params=query_params or None,
                headers=fwd_headers,
                content=body if body else None,
            )
        elapsed_ms = max(0, int((time.perf_counter() - start) * 1000))
        return ProxyResult(
            status_code=resp.status_code,
            body=resp.content,
            headers=_filter_response_headers(resp.headers),
            elapsed_ms=elapsed_ms,
            upstream_path=upstream_path,
        )
    except httpx.TimeoutException:
        elapsed_ms = max(0, int((time.perf_counter() - start) * 1000))
        return ProxyResult(
            status_code=504,
            body=b"",
            headers={},
            elapsed_ms=elapsed_ms,
            upstream_path=upstream_path,
            error_detail="Upstream request timed out.",
        )
    except httpx.RequestError:
        elapsed_ms = max(0, int((time.perf_counter() - start) * 1000))
        return ProxyResult(
            status_code=502,
            body=b"",
            headers={},
            elapsed_ms=elapsed_ms,
            upstream_path=upstream_path,
            error_detail="Failed to connect to upstream service.",
        )


async def probe_health(
    *,
    base_url: str,
    health_check_path: str = "/health",
    timeout_seconds: float = 5.0,
) -> HealthCheckResult:
    """
    Execute an active availability probe against an upstream API health endpoint.
    Completely separate from proxied traffic monitoring.
    """
    try:
        target_url = build_upstream_url(base_url, health_check_path or "/health")
        _, _, _, pinned_ip = validate_upstream_url(target_url)
    except SSRFBlockedError as exc:
        return HealthCheckResult(
            is_healthy=False,
            status_code=None,
            response_time_ms=0,
            target_url=base_url,
            error_message=str(exc),
        )

    connect_url, host_override = _pin_http_url(target_url, pinned_ip)
    req_headers = {"Host": host_override} if host_override else {}

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(
            timeout=timeout_seconds,
            follow_redirects=False,
        ) as client:
            resp = await client.get(connect_url, headers=req_headers)
        elapsed_ms = max(0, int((time.perf_counter() - start) * 1000))
        healthy = 200 <= resp.status_code < 400
        return HealthCheckResult(
            is_healthy=healthy,
            status_code=resp.status_code,
            response_time_ms=elapsed_ms,
            target_url=target_url,
            error_message=None if healthy else f"HTTP {resp.status_code}",
        )
    except httpx.TimeoutException:
        elapsed_ms = max(0, int((time.perf_counter() - start) * 1000))
        return HealthCheckResult(
            is_healthy=False,
            status_code=None,
            response_time_ms=elapsed_ms,
            target_url=target_url,
            error_message="Health probe timed out.",
        )
    except httpx.RequestError:
        elapsed_ms = max(0, int((time.perf_counter() - start) * 1000))
        return HealthCheckResult(
            is_healthy=False,
            status_code=None,
            response_time_ms=elapsed_ms,
            target_url=target_url,
            error_message="Unable to reach upstream service.",
        )
