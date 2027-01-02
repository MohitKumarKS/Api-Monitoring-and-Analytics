# API Sentinel — API Monitoring & Analytics

A full-stack **API Gateway, Observability, and Traffic Security** platform built with **React + TypeScript**, **FastAPI**, **SQLAlchemy 2**, and **PostgreSQL**.

> **Current Status:** **Phases 1–6 Complete.** API Sentinel is a full-stack API Gateway, Observability, and Traffic Security platform with PostgreSQL persistence, Alembic migrations (`0001–0004`), SSRF-protected async reverse proxy, per-API hashed keys, atomic Redis Lua rate limiting, percentile latency analytics, Docker Compose, and GitHub Actions CI. See [ROADMAP.md](ROADMAP.md) for optional post-v1 enhancements.

---

## Currently Implemented Features (Phases 1–6)

- **Authentication & Account Security**
  - User registration and login (`POST /auth/register`, `POST /auth/login`) with **bcrypt** password hashing and **HS256 JWT** access tokens.
  - Profile view and update (`GET /auth/me`, `PUT /auth/me`) and password change (`POST /auth/change-password`).
- **Per-API Key Lifecycle Management (Phase 3)**
  - Dedicated `api_keys` table with SHA-256 `key_hash`, masked `key_prefix`, `rate_limit_rpm`, `is_active`, `last_used_at`, and optional `expires_at`.
  - Multiple keys per API, create/list/revoke/reactivate/rotate/delete (`GET/POST /api-keys`, `PATCH/DELETE /api-keys/{id}`, `POST /api-keys/{id}/rotate`). Raw key displayed **only once** on creation/rotation.
  - Gateway accepts **either** `X-API-Key` (validated via constant-time digest comparison, scoped strictly to its `api_id`, enforcing per-key RPM + `X-RateLimit-*` / `Retry-After` headers) or owner Bearer JWT.
  - Logs attribute gateway hits via `logs.api_key_id` FK without ever persisting raw keys.
  - Dedicated **API Keys** management UI (`/api-keys`).
- **Multi-Tenant Data Isolation**
  - Strict `user_id` / `created_by` ownership scoping across APIs, Logs, CSV Exports, Alerts, Settings, Dashboard, and Analytics.
  - Composite database indexes (`logs(api_id, ip_address, timestamp)`, `alerts(user_id, status, created_at)`) and `ON DELETE CASCADE` / `SET NULL` constraints.
- **Database Migrations**
  - Alembic migration setup (`backend/alembic.ini`, `backend/migrations/versions/0001_initial_schema.py`) verified for upgrade and downgrade paths.
- **Real API Gateway & Reverse Proxy (Phase 2)**
  - Authenticated proxy routes (`/gateway/{api_id}` and `/gateway/{api_id}/{path:path}`) forwarding `GET`, `POST`, `PUT`, `PATCH`, and `DELETE` via async **HTTPX**.
  - **SSRF protection:** allows only `http`/`https`, rejects embedded credentials, unconditionally blocks cloud metadata IPs/hosts (`169.254.169.254`, `metadata.google.internal`, etc.) and private/reserved IPs, pins validated IPs for plain HTTP (mitigating DNS rebinding), sets `follow_redirects=False`, and gates loopback access behind a dev-only allowlist (disabled in production).
  - **Secret redaction:** strips `Authorization`, `X-API-Key`, and `Cookie` headers before forwarding upstream.
  - Captures genuine end-to-end latency with `time.perf_counter()`, real upstream HTTP status codes (and clean `502`/`504` on failure/timeout), and real client IP — tagged `source="gateway"`, `is_simulated=False`.
  - Pre-flight risk engine blocks abusive callers with HTTP `429` **before** forwarding upstream.
- **Active Health Checks (Separate from Traffic Monitoring)**
  - `POST /apis/{api_id}/health-check` and `GET /apis/{api_id}/health-checks` probe the configured `health_check_path` and persist results in a dedicated `health_checks` table with availability %, never polluting traffic logs.
- **3 Independently Runnable Sample Upstream APIs (`sample_apis/`)**
  - `users_service.py` (:8001), `orders_service.py` (:8002 with `/orders/slow`), `payments_service.py` (:8003 with `/payments/fail`). See [sample_apis/README.md](sample_apis/README.md).
- **API Registry**
  - Full CRUD (`GET/POST /apis`, `PUT/DELETE /apis/{id}`) with URL validation, configurable `health_check_path` & `timeout_seconds`, copyable gateway URL, edit modal, and health-probe modal.
- **Logs, Search, Filters & CSV Export**
  - Server-side search (endpoint/IP), HTTP method filter, status group filter (`2xx`/`3xx`/`4xx`/`5xx`), API filter, and pagination (`GET /logs`).
  - Authenticated streaming CSV export (`GET /logs/export`).
  - Explicit `is_simulated` flag distinguishing synthetic demo logs (`POST /logs/simulate-traffic`, `seed.py`) from real requests hitting `/logs/protected-api`.
- **Atomic Redis Rate Limiting & Traffic Protection (Phase 4)**
  - Fixed-window atomic Redis **Lua script** (`INCR` + `PEXPIRE` on first hit + `PTTL`) eliminating race conditions.
  - Explicit configurable outage policy via `REDIS_FAILURE_POLICY`:
    - `db_fallback` (default): enforces limits via PostgreSQL count window (or thread-safe memory window for login).
    - `fail_closed`: returns HTTP `503` when Redis is unreachable.
    - `fail_open`: explicitly opts into allowing requests with warning logs.
  - Layered gateway protection: **per-key RPM** → **per-API RPM** (`apis.rate_limit_rpm`) → **IP risk engine** (`429` before forwarding upstream) with `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Backend`, and `Retry-After` headers.
  - Brute-force protection on `POST /auth/login` (`LOGIN_RATE_LIMIT_PER_MINUTE`).
  - Honest `/health` endpoint reporting real PostgreSQL connectivity and Redis status (`disabled` / `ok` / `unavailable`).
- **Rule-Based IP Risk Scoring & Deduplicated Alerts**
  - Route-level demo protection (`GET /logs/protected-api`) using `compute_risk()` across frequency (60s), API-scoped non-429 error count (5m), and burst ratio (10s vs 60s baseline).
  - Measures genuine handler duration with `time.perf_counter()`.
  - Enforces user-configured `Settings.alert_threshold` (HTTP 429 block) and `Settings.alerts_enabled` with alert cooldown deduplication.
  - Alerts management page (`GET /alerts`, `PATCH /alerts/{id}/resolve`) with detail modal.
- **Observability & Percentile Analytics (Phase 5)**
  - Real `p50`, `p95`, and `p99` latency percentiles (linear interpolation matching PostgreSQL `percentile_cont`).
  - Time-range filtering (`1h`, `24h`, `7d`, `30d`), per-API filtering, and **Live Only vs. Include Demo** toggle showing exact `live_count` / `simulated_count` breakdown.
  - Per-API **availability %** derived strictly from active `health_checks` probes (never conflated with traffic logs).
  - Consolidated SQL aggregate queries (`SUM(CASE WHEN ...)`) + real 24h vs previous-24h KPI deltas.
  - Vite `manualChunks` code splitting separating React, Recharts, and UI primitives.
- **Automated Backend Tests**
  - Pytest + HTTPX suite (`backend/tests/`) covering auth, tenant isolation, API CRUD, log filtering/export, risk scoring, alert deduplication, SSRF protection, real TCP reverse-proxy forwarding, header redaction, health checks, API key lifecycle, Redis outage policies, and analytics percentiles (**52 tests passing**).
- **Docker Compose & GitHub Actions CI (Phase 6)**
  - `docker-compose.yml` wires PostgreSQL 16, Redis 7, backend, Nginx-served frontend, and all 3 sample upstream APIs.
  - `.github/workflows/ci.yml` validates Pytest, Alembic SQLite/PostgreSQL migrations, Vite production build, and Compose config on every push/PR.
  - See [DEPLOYMENT.md](DEPLOYMENT.md) for the production security checklist.

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Frontend | React 18, TypeScript, Vite 6, Tailwind CSS v4, Radix UI, Recharts, Axios |
| Backend | FastAPI, Python 3.11+, SQLAlchemy 2, Alembic, Pydantic v2 |
| Database | PostgreSQL (SQLite supported for isolated tests) |
| Security | `bcrypt`, `python-jose` (HS256 JWT), SHA-256 hashed API keys |
| Testing | Pytest + HTTPX TestClient |

---

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for the current implemented modular monolith architecture and the target gateway/observability architecture.

---

## Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL 14+

---

## Quick Start

### Option A — One-Command Docker Compose (Recommended)

```bash
docker compose up --build
```

Starts PostgreSQL, Redis, backend (`:8000`, auto-runs Alembic migrations), frontend (`:5173`), and all 3 sample APIs (`:8001–8003`). See [DEPLOYMENT.md](DEPLOYMENT.md) for production configuration.

### Option B — Local Manual Setup

### 1. Create PostgreSQL Database

```sql
CREATE DATABASE api_monitor;
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
venv\Scripts\activate      # Windows (use: source venv/bin/activate on macOS/Linux)
pip install -r requirements-dev.txt

copy .env.example .env     # Configure DATABASE_URL and a strong 32+ char SECRET_KEY
```

Run migrations (recommended over auto table creation):

```bash
alembic upgrade head
```

Optional: seed an explicitly labeled **demo** dataset (`is_simulated=True`):

```bash
python -m app.seed
```

Start the API server:

```bash
uvicorn app.main:app --reload --port 8000
```

API docs: `http://localhost:8000/docs` · Health check: `http://localhost:8000/health`

### 3. Frontend Setup

```bash
cd frontend
npm install
copy .env.example .env     # Defaults to VITE_API_URL=http://localhost:8000
npm run dev
```

Frontend URL: `http://localhost:5173`

### 4. Running Automated Tests

```bash
cd backend
pytest -v
```

Tests run against an isolated in-memory SQLite database with foreign keys enabled (`PRAGMA foreign_keys=ON`) and never touch your PostgreSQL database.

### 5. Database Migration Commands

```bash
cd backend
alembic current                 # Show current revision
alembic upgrade head            # Apply all migrations
alembic downgrade -1            # Revert last migration
alembic revision -m "message"   # Create a new migration
```

---

## Current Limitations (Honest Status)

- External email/Slack notifications and TOTP 2FA toggles persist user preferences only (no external delivery wired yet).
- Fixed-window rate limiting allows up to ~2× burst across window boundaries; paired with the IP risk engine to mitigate bursts.
- Docker Compose and live Redis container execution were not executed inside this environment (Docker Desktop daemon stopped / Redis not installed locally); CI and unit tests cover Compose syntax and atomic Redis Lua logic.
- Frontend has 43 unused UI packages inherited from an earlier template; cleanup and `tsc` dev dependency remain optional backlog items.

---

## Roadmap

See [ROADMAP.md](ROADMAP.md) for Phases 2–6.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).
