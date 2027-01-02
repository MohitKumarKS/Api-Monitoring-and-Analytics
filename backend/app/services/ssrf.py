"""
SSRF protection, safe upstream URL construction, and header redaction utilities.
"""
import ipaddress
import posixpath
import socket
from urllib.parse import urlsplit, urlunsplit

from app.core.config import config

_ALLOWED_SCHEMES = {"http", "https"}

_BLOCKED_METADATA_HOSTS = {
    "metadata.google.internal",
    "metadata.goog",
    "metadata.azure.com",
    "metadata.ec2.internal",
}

_BLOCKED_METADATA_IPS = {
    ipaddress.ip_address("169.254.169.254"),
    ipaddress.ip_address("100.100.100.200"),
    ipaddress.ip_address("fd00:ec2::254"),
}

SENSITIVE_HEADER_NAMES = frozenset({
    "authorization",
    "proxy-authorization",
    "x-api-key",
    "api-key",
    "x-auth-token",
    "cookie",
    "set-cookie",
    "x-csrf-token",
})


class SSRFBlockedError(ValueError):
    """Raised when an upstream URL violates gateway security policy."""


def redact_headers(headers: dict[str, str]) -> dict[str, str]:
    """Return a copy of headers with credential/cookie values redacted."""
    return {
        k: ("[REDACTED]" if k.lower() in SENSITIVE_HEADER_NAMES else v)
        for k, v in headers.items()
    }


def _is_dev_allowed_host(hostname: str, ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if config.ENVIRONMENT == "production":
        return False
    if not config.GATEWAY_ALLOW_LOCAL_IN_DEV:
        return False
    if hostname.lower() not in config.GATEWAY_ALLOWED_LOCAL_HOSTS:
        return False
    # In non-production dev allowlist mode, explicitly listed hosts may resolve
    # to loopback (localhost/127.0.0.1) or private Docker Compose bridge networks.
    # Link-local / cloud metadata IPs remain unconditionally blocked above.
    return ip_obj.is_loopback or ip_obj.is_private


def _check_ip_allowed(hostname: str, ip_str: str) -> None:
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError as exc:
        raise SSRFBlockedError(f"Invalid resolved IP address for upstream host.") from exc

    # Unwrap IPv4-mapped IPv6 addresses (e.g., ::ffff:169.254.169.254)
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped

    if ip_obj in _BLOCKED_METADATA_IPS or ip_obj.is_link_local:
        raise SSRFBlockedError("Upstream target points to a blocked metadata or link-local address.")

    if _is_dev_allowed_host(hostname, ip_obj):
        return

    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        raise SSRFBlockedError(
            "Upstream target resolves to a disallowed private, loopback, or internal IP."
        )


def validate_upstream_url(url: str) -> tuple[str, str, int | None, str]:
    """
    Validate an upstream URL against SSRF policy and resolve its IP immediately.

    Returns (scheme, hostname, port, pinned_ip_str).
    Raises SSRFBlockedError if the URL is disallowed or cannot be resolved safely.
    """
    if not url or any(ord(ch) < 32 for ch in url):
        raise SSRFBlockedError("Invalid upstream URL.")

    parsed = urlsplit(url.strip())
    scheme = parsed.scheme.lower()
    if scheme not in _ALLOWED_SCHEMES:
        raise SSRFBlockedError("Only http:// and https:// upstream schemes are allowed.")

    if parsed.username is not None or parsed.password is not None:
        raise SSRFBlockedError("Embedded credentials in upstream URLs are not allowed.")

    hostname = parsed.hostname
    if not hostname:
        raise SSRFBlockedError("Upstream URL must include a hostname.")

    lower_host = hostname.lower()
    if lower_host in _BLOCKED_METADATA_HOSTS:
        raise SSRFBlockedError("Upstream target points to a blocked metadata host.")

    port = parsed.port or (443 if scheme == "https" else 80)

    # Direct IP literal check
    try:
        ipaddress.ip_address(lower_host)
        _check_ip_allowed(lower_host, lower_host)
        return scheme, lower_host, port, lower_host
    except ValueError:
        pass

    # DNS resolution check (all returned records must pass policy)
    try:
        addr_infos = socket.getaddrinfo(lower_host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise SSRFBlockedError("Upstream hostname could not be resolved.") from exc

    if not addr_infos:
        raise SSRFBlockedError("Upstream hostname resolved to no addresses.")

    resolved_ips: list[str] = []
    for info in addr_infos:
        ip_str = info[4][0]
        _check_ip_allowed(lower_host, ip_str)
        if ip_str not in resolved_ips:
            resolved_ips.append(ip_str)

    return scheme, lower_host, port, resolved_ips[0]


def build_upstream_url(base_url: str, subpath: str = "") -> str:
    """
    Safely join a registered API base_url with a caller-supplied subpath.
    Prevents host override, protocol-relative URLs, backslashes, and '..' traversal.
    """
    if "\\" in subpath or any(ord(ch) < 32 for ch in subpath):
        raise SSRFBlockedError("Invalid characters in request path.")

    if subpath.startswith("//") or "://" in subpath:
        raise SSRFBlockedError("Absolute URLs are not allowed in gateway path.")

    stripped_sub = subpath.lstrip("/")
    segments = [seg for seg in stripped_sub.split("/") if seg != ""]
    if any(seg in {".", ".."} for seg in segments):
        raise SSRFBlockedError("Path traversal segments are not allowed.")

    base = urlsplit(base_url.strip())
    if base.scheme.lower() not in _ALLOWED_SCHEMES or not base.hostname:
        raise SSRFBlockedError("Registered base_url is invalid.")

    base_segments = [seg for seg in base.path.strip("/").split("/") if seg != ""]
    joined_path = "/".join([*base_segments, *segments])
    normalized_path = posixpath.normpath("/" + joined_path) if joined_path else "/"
    # Collapse leading double slash (POSIX normpath preserves exactly two leading slashes!)
    while normalized_path.startswith("//"):
        normalized_path = normalized_path[1:]
    if not normalized_path.startswith("/"):
        normalized_path = "/" + normalized_path

    candidate = urlunsplit((base.scheme.lower(), base.netloc, normalized_path, "", ""))
    check = urlsplit(candidate)
    if check.scheme != base.scheme.lower() or check.netloc != base.netloc:
        raise SSRFBlockedError("Constructed upstream URL does not match registered host.")

    return candidate
