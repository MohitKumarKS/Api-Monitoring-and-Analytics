# API Sentinel — API Monitoring & Analytics

A full-stack **API Gateway, Observability, and Traffic Security** platform built with **React + TypeScript**, **FastAPI**, **SQLAlchemy 2**, and **PostgreSQL**.

> **Current Status:** Phase 1 (Engineering Stabilization) and **Phase 2 (Real API Gateway, SSRF-Protected Reverse Proxy & Active Health Checks)** are complete. Multi-key API credential validation (Phase 3) and Redis-backed atomic rate limiting (Phase 4) are **planned** and tracked honestly in [ROADMAP.md](ROADMAP.md).

---

## Currently Implemented Features (Phases 1 & 2)

- **Authentication & Account Security**
  - User registration and login (`POST /auth/register`, `POST /auth/login`) with **bcrypt** password hashing and **HS256 JWT** access tokens.
  - Profile view and update (`GET /auth/me`, `PUT /auth/me`) and password change (`POST /auth/change-password`).
  - Hashed API key rotation (`POST /auth/generate-api-key`) storing SHA-256 hash + masked prefix; raw key shown once at generation. *(Note: incoming `x-api-key` validation for proxied traffic is planned for Phase 3.)*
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
- **Rule-Based IP Risk Scoring & Deduplicated Alerts**
  - Route-level demo protection (`GET /logs/protected-api`) using `compute_risk()` across frequency (60s), API-scoped non-429 error count (5m), and burst ratio (10s vs 60s baseline).
  - Measures genuine handler duration with `time.perf_counter()`.
  - Enforces user-configured `Settings.alert_threshold` (HTTP 429 block) and `Settings.alerts_enabled` with alert cooldown deduplication.
  - Alerts management page (`GET /alerts`, `PATCH /alerts/{id}/resolve`) with detail modal.
- **Analytics Dashboard**
  - Recharts visualizations backed by PostgreSQL with real 24h vs previous-24h KPI deltas (no hardcoded percentage deltas).
- **Automated Backend Tests**
  - Pytest + HTTPX suite (`backend/tests/`) covering auth, tenant isolation, API CRUD, log filtering/export, risk scoring, alert deduplication, SSRF protection, real TCP reverse-proxy forwarding, header redaction, and health checks.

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

- Gateway authentication currently uses the caller's JWT Bearer token; dedicated multi-key `x-api-key` validation is scheduled for **Phase 3**.
- External email/Slack notifications and TOTP 2FA toggles persist user preferences only (no external delivery wired yet).
- Rate limiting currently queries PostgreSQL directly; atomic Redis rate limiting is scheduled for **Phase 4**.
- Frontend has 43 unused UI packages inherited from an earlier template; cleanup and `tsc` dev dependency are tracked for **Phase 5**.

---

## Roadmap

See [ROADMAP.md](ROADMAP.md) for Phases 2–6.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).
