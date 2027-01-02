# Architecture — API Sentinel

API Sentinel follows a **modular monolith** architecture so backend concerns stay cleanly separated while keeping local development and deployment simple.

---

## Current Implemented Architecture (Phases 1–6)

```text
React + TypeScript SPA (Vite + Tailwind v4 + Recharts)
        │  Axios + JWT Bearer Token
        ▼
FastAPI Modular Monolith (backend/app/main.py)
  ├── core/       config validation, bcrypt/JWT/API-key hashing, HTTPBearer dep,
  │               dual gateway_auth (X-API-Key OR owner Bearer JWT)
  ├── routes/     auth (+ login throttling), apis (+ health checks), api_keys,
  │               gateway, logs, dashboard, analytics, alerts, settings
  ├── schemas/    Pydantic v2 request/response validation contracts
  ├── services/   ssrf guard, async httpx proxy_service, atomic redis_limiter,
  │               analytics, rule-based risk & alert engine
  └── models/     SQLAlchemy 2 ORM (User, API, APIKey, Log, Alert, Settings, HealthCheck)
        │                       │                       │
        ▼                       ▼                       ▼
PostgreSQL (Alembic 0004)   Redis (atomic Lua RL)   Upstream APIs (/gateway/*)
```

### Rate Limiting & Outage Policy (`services/redis_limiter.py`)
- **Algorithm:** Fixed-window counter executed atomically via Redis Lua script (`INCR` + `PEXPIRE` on first hit + `PTTL`). Trade-off: O(1) memory and atomic under concurrency, with up to ~2× burst across window boundaries (mitigated by the additive IP risk engine).
- **Explicit Outage Policy (`REDIS_FAILURE_POLICY`):**
  - `db_fallback` (default): falls back to PostgreSQL window counts for gateway traffic and a thread-safe in-memory window for `POST /auth/login`.
  - `fail_closed`: rejects requests with HTTP `503 Service Unavailable` and marks `/health` as `degraded`.
  - `fail_open`: explicitly allows traffic while logging warnings.
- **Layered Enforcement Order on `/gateway/{api_id}/*`:**
  1. Auth (`X-API-Key` or owner JWT)
  2. Per-key RPM (`api_keys.rate_limit_rpm`)
  3. Per-API RPM (`apis.rate_limit_rpm`)
  4. IP Risk Engine (`compute_risk()` vs user `Settings.alert_threshold`)
  5. SSRF check & proxy forwarding

### API Key & Gateway Auth Model
- `api_keys` stores **only** SHA-256 `key_hash` and masked `key_prefix` (`aps_...`), scoped strictly to `(user_id, api_id)`.
- Incoming `X-API-Key` credentials are validated using constant-time digest comparison (`hmac.compare_digest`), checked for `is_active`, expiry, and target `api_id` match (`403` on cross-API use).
- Per-key `rate_limit_rpm` is enforced on `/gateway/{api_id}/*` with `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `Retry-After` headers. Logs attribute requests via `logs.api_key_id` FK (never raw keys).

### Gateway & SSRF Defense Model
- `/gateway/{api_id}/{path:path}` accepts either a valid `X-API-Key` scoped to `api_id` or the owning user's Bearer JWT.
- Every outbound proxy call and health probe runs `build_upstream_url()` + `validate_upstream_url()`:
  - Schemes limited to `http`/`https`; embedded credentials rejected.
  - Cloud metadata hosts/IPs (`169.254.169.254`, `metadata.google.internal`, etc.) blocked unconditionally.
  - Private, loopback, link-local, multicast, reserved, and unspecified IPs blocked by default.
  - Loopback (`127.0.0.1`, `localhost`) allowed **only** when `ENVIRONMENT != "production"`, `GATEWAY_ALLOW_LOCAL_IN_DEV=true`, and hostname appears in `GATEWAY_ALLOWED_LOCAL_HOSTS`.
  - Plain HTTP connects directly to the validated pinned IP with the original `Host` header (preventing DNS rebinding TOCTOU).
  - `follow_redirects=False` blocks redirect-based SSRF.
  - `Authorization`, `X-API-Key`, and `Cookie` headers are stripped before forwarding upstream.
- Active health probes store results in `health_checks`, strictly separated from proxied traffic in `logs` (`source="gateway"`, `is_simulated=False`).

### Tenant Isolation Model
- Every `API` belongs to a `User` (`apis.created_by`).
- Every `Log` belongs to an `API` (`logs.api_id -> apis.id ON DELETE CASCADE`).
- Every `Alert` belongs to a `User` (`alerts.user_id -> users.id ON DELETE CASCADE`) and optionally an `API` (`alerts.api_id -> apis.id ON DELETE SET NULL`).
- Every `Settings` record is 1:1 with a `User` (`settings.user_id`).
- All protected endpoints derive the acting user from the validated JWT (`get_current_user`) and filter queries strictly by that user's ownership.

### Risk Engine Design (`services/rate_limiter.py`)
Additive deterministic score clamped to `[0, 100]` per `(api_id, ip_address)`:
1. **Request Frequency** within `DEFAULT_FREQ_WINDOW_SECONDS` (60s)
2. **Non-429 Error Count** within `DEFAULT_ERROR_WINDOW_SECONDS` (300s), scoped to the same API so errors on one API do not bleed into another and 429 rejections never create an infinite self-feeding loop
3. **Burst Ratio** comparing requests/sec in `DEFAULT_SPIKE_WINDOW_SECONDS` (10s) against the 60s baseline rate

Only non-simulated logs (`is_simulated = False`) feed risk scoring. The primary `risk_reason` is chosen from the highest-weighted contributing signal. Alerts are deduplicated per `(user_id, api_id, ip_address, severity)` within `ALERT_COOLDOWN_SECONDS`.

---

## Target Architecture (Phases 2–6 — Planned)

```text
Client Applications
        │
        ▼
API Gateway / Reverse Proxy  (/gateway/{api_id}/{path:path})
        │
        ▼
API Key Auth + Atomic Redis Rate Limiter + IP Risk Engine
        │
        ├──▶ Upstream Registered APIs (via async HTTPX, SSRF-protected)
        │
        └──▶ Request/Response Instrumentation (real latency, redacted headers)
                    │
        ┌───────────┴───────────┐
        ▼                       ▼
   PostgreSQL                 Redis
   (APIs, logs, alerts,       (rate limits,
    keys, health checks)       caching)
        │
        ▼
React Monitoring Dashboard (Analytics, p50/p95/p99, Live Alerts)
```

Key architectural principles:
- **Never conflate health checks with traffic monitoring.** Active uptime probes and proxied request logs are distinct data sources.
- **Redact secrets at ingestion.** Never persist `Authorization`, `X-API-Key`, cookies, or raw API keys.
- **Explicit failure policies.** Redis outages will follow a documented fail-safe/fallback policy rather than silent accidental bypass.
