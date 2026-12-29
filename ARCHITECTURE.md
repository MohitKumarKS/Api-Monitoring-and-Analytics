# Architecture — API Sentinel

API Sentinel follows a **modular monolith** architecture so backend concerns stay cleanly separated while keeping local development and deployment simple.

---

## Current Implemented Architecture (Phase 1)

```text
React + TypeScript SPA (Vite + Tailwind v4 + Recharts)
        │  Axios + JWT Bearer Token
        ▼
FastAPI Modular Monolith (backend/app/main.py)
  ├── core/       config validation, bcrypt/JWT/API-key hashing, HTTPBearer dep
  ├── routes/     auth, apis, logs, dashboard, analytics, alerts, settings
  ├── schemas/    Pydantic v2 request/response validation contracts
  ├── services/   analytics aggregations, rule-based risk & alert engine
  └── models/     SQLAlchemy 2 ORM (User, API, Log, Alert, Settings)
        │
        ▼
PostgreSQL (managed via Alembic migrations)
```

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
