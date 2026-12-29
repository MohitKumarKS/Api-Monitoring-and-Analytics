"""
Atomic fixed-window rate limiting backed by Redis Lua scripts with an explicit,
configurable outage policy:

  - db_fallback (default): use PostgreSQL/caller-supplied fallback counter so
    limits remain enforced when Redis is unconfigured or unreachable.
  - fail_closed: return HTTP 503 when Redis is unavailable (strictest security).
  - fail_open: allow requests and emit a warning log (availability-first opt-in).

Algorithm:
  Fixed-window counter executed atomically via Redis Lua script:
    current = INCR(key)
    if current == 1 then PEXPIRE(key, window_ms)
    ttl = PTTL(key)
    return {current, ttl}

Trade-off:
  Fixed-window counters are O(1) memory and fast, though up to 2x burst traffic
  can occur right across a window boundary. Combined with API Sentinel's
  additive IP risk engine (frequency + errors + burst ratio), boundary bursts
  remain mitigated.
"""
import logging
import math
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

from app.core.config import config

logger = logging.getLogger("api_sentinel.rate_limit")

_ATOMIC_FIXED_WINDOW_LUA = """
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("PEXPIRE", KEYS[1], ARGV[1])
end
local ttl = redis.call("PTTL", KEYS[1])
return {current, ttl}
"""

_redis_client = None
_redis_init_attempted = False
_init_lock = threading.Lock()

# Thread-safe in-memory fixed-window fallback (used for login throttling when
# Redis is unavailable and no DB log counter applies)
_memory_lock = threading.Lock()
_memory_windows: dict[str, tuple[int, float]] = {}


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int
    backend: str          # "redis" | "db_fallback" | "memory_fallback" | "fail_open" | "fail_closed"
    service_unavailable: bool = False


def set_redis_client(client) -> None:
    """Inject a Redis client (primarily for deterministic testing)."""
    global _redis_client, _redis_init_attempted
    with _init_lock:
        _redis_client = client
        _redis_init_attempted = True


def reset_redis_client() -> None:
    """Reset cached Redis client state (useful in tests)."""
    global _redis_client, _redis_init_attempted
    with _init_lock:
        _redis_client = None
        _redis_init_attempted = False
    with _memory_lock:
        _memory_windows.clear()


def _get_redis_client():
    global _redis_client, _redis_init_attempted
    if _redis_init_attempted:
        return _redis_client
    with _init_lock:
        if _redis_init_attempted:
            return _redis_client
        _redis_init_attempted = True
        if not config.REDIS_URL:
            _redis_client = None
            return None
        try:
            import redis

            _redis_client = redis.from_url(
                config.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
        except Exception as exc:
            logger.warning("Failed to initialize Redis client: %s", type(exc).__name__)
            _redis_client = None
        return _redis_client


def check_redis_health() -> str:
    """
    Return honest Redis status:
      - "disabled"    when REDIS_URL is unset and no injected client exists
      - "ok"          when PING succeeds
      - "unavailable" when configured but unreachable/erroring
    """
    client = _get_redis_client()
    if client is None:
        return "unavailable" if config.REDIS_URL else "disabled"
    try:
        return "ok" if client.ping() else "unavailable"
    except Exception:
        return "unavailable"


def _check_memory_window(key: str, limit: int, window_seconds: int) -> RateLimitDecision:
    now = time.monotonic()
    with _memory_lock:
        count, expires_at = _memory_windows.get(key, (0, 0.0))
        if now >= expires_at:
            count = 0
            expires_at = now + window_seconds
        count += 1
        _memory_windows[key] = (count, expires_at)
        remaining = max(0, limit - count)
        retry_after = max(1, math.ceil(expires_at - now))
        # Lightweight opportunistic pruning
        if len(_memory_windows) > 4096:
            expired_keys = [k for k, (_, exp) in _memory_windows.items() if now >= exp]
            for k in expired_keys:
                del _memory_windows[k]
    return RateLimitDecision(
        allowed=count <= limit,
        limit=limit,
        remaining=remaining,
        retry_after_seconds=retry_after if count > limit else 0,
        backend="memory_fallback",
    )


def _handle_outage(
    *,
    key: str,
    limit: int,
    window_seconds: int,
    db_count_fn: Optional[Callable[[], int]],
    use_memory_fallback: bool,
) -> RateLimitDecision:
    policy = config.REDIS_FAILURE_POLICY

    if policy == "fail_closed":
        logger.error("Redis unavailable under fail_closed policy for key=%s", key)
        return RateLimitDecision(
            allowed=False,
            limit=limit,
            remaining=0,
            retry_after_seconds=10,
            backend="fail_closed",
            service_unavailable=True,
        )

    if policy == "fail_open":
        logger.warning("Redis unavailable under fail_open policy; allowing key=%s", key)
        return RateLimitDecision(
            allowed=True,
            limit=limit,
            remaining=limit,
            retry_after_seconds=0,
            backend="fail_open",
        )

    # Default policy: db_fallback (or memory_fallback for non-logged endpoints like /auth/login)
    if db_count_fn is not None:
        current = int(db_count_fn())
        allowed = current < limit
        remaining = max(0, limit - current - (1 if allowed else 0))
        return RateLimitDecision(
            allowed=allowed,
            limit=limit,
            remaining=remaining,
            retry_after_seconds=0 if allowed else window_seconds,
            backend="db_fallback",
        )

    if use_memory_fallback:
        return _check_memory_window(key, limit, window_seconds)

    return RateLimitDecision(
        allowed=True,
        limit=limit,
        remaining=limit,
        retry_after_seconds=0,
        backend="db_fallback",
    )


def check_rate_limit(
    *,
    key: str,
    limit: int,
    window_seconds: int = 60,
    db_count_fn: Optional[Callable[[], int]] = None,
    use_memory_fallback: bool = False,
) -> RateLimitDecision:
    """
    Evaluate a rate limit using Redis atomic Lua script when available, or the
    explicit configured REDIS_FAILURE_POLICY otherwise.
    """
    client = _get_redis_client()
    if client is not None:
        try:
            window_ms = int(window_seconds * 1000)
            result = client.eval(_ATOMIC_FIXED_WINDOW_LUA, 1, key, window_ms)
            current = int(result[0])
            pttl_ms = int(result[1])
            retry_after = max(1, math.ceil(pttl_ms / 1000)) if pttl_ms > 0 else window_seconds
            allowed = current <= limit
            remaining = max(0, limit - current)
            return RateLimitDecision(
                allowed=allowed,
                limit=limit,
                remaining=remaining,
                retry_after_seconds=0 if allowed else retry_after,
                backend="redis",
            )
        except Exception as exc:
            logger.warning("Redis rate limiter error (%s); applying policy=%s", type(exc).__name__, config.REDIS_FAILURE_POLICY)
            return _handle_outage(
                key=key,
                limit=limit,
                window_seconds=window_seconds,
                db_count_fn=db_count_fn,
                use_memory_fallback=use_memory_fallback,
            )

    # Redis not configured: apply explicit policy when fail_closed, else fallback
    if config.REDIS_FAILURE_POLICY == "fail_closed" and config.REDIS_URL:
        return _handle_outage(
            key=key,
            limit=limit,
            window_seconds=window_seconds,
            db_count_fn=db_count_fn,
            use_memory_fallback=use_memory_fallback,
        )

    if db_count_fn is not None:
        current = int(db_count_fn())
        allowed = current < limit
        remaining = max(0, limit - current - (1 if allowed else 0))
        return RateLimitDecision(
            allowed=allowed,
            limit=limit,
            remaining=remaining,
            retry_after_seconds=0 if allowed else window_seconds,
            backend="db_fallback",
        )

    if use_memory_fallback:
        return _check_memory_window(key, limit, window_seconds)

    return RateLimitDecision(
        allowed=True,
        limit=limit,
        remaining=limit,
        retry_after_seconds=0,
        backend="fail_open",
    )
