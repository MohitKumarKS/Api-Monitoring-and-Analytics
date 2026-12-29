# API Sentinel — API Monitoring & Analytics

A full-stack **API Gateway, Observability, and Traffic Security** platform built with **React + TypeScript**, **FastAPI**, **SQLAlchemy 2**, and **PostgreSQL**.

> **Current Status:** Phase 1 (Engineering Stabilization) is complete. Real reverse-proxy monitoring (Phase 2), dedicated multi-key API credential validation (Phase 3), and Redis-backed atomic rate limiting (Phase 4) are **planned** and documented honestly in [ROADMAP.md](ROADMAP.md).

---

## Currently Implemented Features (Phase 1)

- **Authentication & Account Security**
  - User registration and login (`POST /auth/register`, `POST /auth/login`) with **bcrypt** password hashing and **HS256 JWT** access tokens.
  - Profile view and update (`GET /auth/me`, `PUT /auth/me`) and password change (`POST /auth/change-password`).
  - Hashed API key rotation (`POST /auth/generate-api-key`) storing SHA-256 hash + masked prefix; raw key shown once at generation. *(Note: incoming `x-api-key` validation for proxied traffic is planned for Phase 3.)*
- **Multi-Tenant Data Isolation**
  - Strict `user_id` / `created_by` ownership scoping across APIs, Logs, CSV Exports, Alerts, Settings, Dashboard, and Analytics.
  - Composite database indexes (`logs(api_id, ip_address, timestamp)`, `alerts(user_id, status, created_at)`) and `ON DELETE CASCADE` / `SET NULL` constraints.
- **Database Migrations**
  - Alembic migration setup (`backend/alembic.ini`, `backend/migrations/versions/0001_initial_schema.py`) verified for upgrade and downgrade paths.
- **API Metadata Registry**
  - Full CRUD (`GET/POST /apis`, `PUT/DELETE /apis/{id}`) with URL scheme validation, edit modal, detail modal, and search.
  - *Limitation:* Registering a URL currently stores metadata only — reverse-proxy forwarding and health checks are planned for Phase 2.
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
  - Pytest + HTTPX TestClient suite (`backend/tests/`) covering auth, tenant isolation, API CRUD, log filtering/export, risk scoring correctness, and alert deduplication.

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

- Registered API URLs are metadata only; real reverse-proxy traffic capture is scheduled for **Phase 2**.
- `GET /logs/protected-api` is a single route-level demonstration limiter, not global gateway protection.
- External email/Slack notifications and TOTP 2FA toggles persist user preferences only (no external delivery wired yet).
- API key rotation stores a single hashed key per user; multi-key lifecycle and `x-api-key` validation are scheduled for **Phase 3**.
- Rate limiting currently queries PostgreSQL directly; atomic Redis rate limiting is scheduled for **Phase 4**.
- Frontend has 43 unused UI packages inherited from an earlier template; cleanup and `tsc` dev dependency are tracked for upcoming hygiene.

---

## Roadmap

See [ROADMAP.md](ROADMAP.md) for Phases 2–6.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).
