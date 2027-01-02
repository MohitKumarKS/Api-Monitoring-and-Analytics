# API Sentinel — Engineering Roadmap

This roadmap tracks verified completed milestones and planned phases. Planned items are **not** yet implemented.

---

## Phase 1 — Engineering Stabilization & Quality ✅ (Completed)
- [x] Standardize configuration via environment variables (no weak secret fallbacks in production)
- [x] Explicit CORS origins, safe global exception handler, real DB `/health` probe
- [x] Upgrade password hashing directly to `bcrypt` and JWT expiry to timezone-aware UTC
- [x] Enforce strict tenant isolation (`user_id`/`api_id`) across APIs, Logs, Exports, Alerts, Dashboard, and Analytics
- [x] Fix `api_id=0` foreign-key bug and measure handler duration with `time.perf_counter()`
- [x] Add `is_simulated` flag distinguishing synthetic demo logs from real traffic
- [x] Add composite indexes (`logs(api_id, ip_address, timestamp)`, `alerts(user_id, status, created_at)`)
- [x] Introduce Alembic migrations (`0001_initial_schema.py`) verified for upgrade/downgrade
- [x] Fix IP risk scoring (API-scoped error window, exclude 429 loop, baseline burst ratio, highest-weight reason)
- [x] Deduplicate alerts via cooldown window and honor `Settings.alert_threshold` / `alerts_enabled`
- [x] Hash user API key with SHA-256 and reveal full key once on rotation
- [x] Wire frontend Profile Save, Password Change, Edit API, View API/Alert details, Navbar search/alert badge, and real 24h KPI deltas
- [x] Add automated Pytest suite (`backend/tests/`)

---

## Phase 2 — Real API Gateway & Reverse Proxy ✅ (Completed)
- [x] Add async `httpx` reverse-proxy router (`/gateway/{api_id}/{path:path}`) supporting `GET`, `POST`, `PUT`, `PATCH`, `DELETE`
- [x] Forward safe headers/body and strip sensitive headers (`Authorization`, `X-API-Key`, `Cookie`) before forwarding
- [x] Measure genuine end-to-end upstream proxy latency (`time.perf_counter()`) and capture real status codes, `502`/`504` errors, and client IP
- [x] Enforce SSRF protection (approved `http`/`https` schemes, reject metadata/private/reserved IPs, HTTP IP pinning, `follow_redirects=False`, dev-only local allowlist)
- [x] Add 3 independently runnable sample FastAPI services (`sample_apis/`) for integration testing and demos
- [x] Separate active health-check availability probes (`health_checks` table) from live proxied traffic monitoring (`logs` table)
- [x] Show gateway URLs, source badges (`GATEWAY`, `PROTECTED`, `DEMO`), and health probe history in the UI

---

## Phase 3 — Professional API Key Lifecycle Management ✅ (Completed)
- [x] Add dedicated `api_keys` table (`user_id`, `api_id`, `name`, `key_prefix`, `key_hash`, `rate_limit_rpm`, `is_active`, `last_used_at`, `expires_at`, `created_at`) + `logs.api_key_id` FK (Alembic `0003`)
- [x] Support multiple keys per API, revocation, reactivation, rotation, and expiry enforcement
- [x] Validate incoming `X-API-Key` credentials on `/gateway/*` routes with constant-time digest check, API scoping, and per-key RPM limiting
- [x] Build dedicated API Keys management UI page (`/api-keys`) with one-time key reveal

---

## Phase 4 — Advanced Traffic Security & Redis Rate Limiting ✅ (Completed)
- [x] Per-API (`apis.rate_limit_rpm`, Alembic `0004`) and per-key rate limits
- [x] Atomic Redis Lua fixed-window rate limiter (`INCR` + `PEXPIRE` + `PTTL`)
- [x] Explicit configurable outage policy (`db_fallback` | `fail_closed` | `fail_open`) — never silent accidental fail-open
- [x] Standard rate-limit response headers (`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Backend`, `Retry-After`)
- [x] Brute-force rate limiting on `POST /auth/login`
- [x] Honest `/health` status reporting real PostgreSQL & Redis states

---

## Phase 5 — Observability & Analytics ✅ (Completed)
- [x] Percentile latency analytics (`p50`, `p95`, `p99`)
- [x] Per-API availability & uptime metrics (derived strictly from independent `health_checks` probes)
- [x] Time-range selector (`1h`, `24h`, `7d`, `30d`), per-API selector, and live-only vs demo-data toggle
- [x] Consolidate dashboard & analytics SQL queries using conditional sums (`SUM(CASE WHEN ...)`)
- [x] Split frontend Vite bundle chunks (`react`, `charts`, `ui`) to eliminate oversized chunk warning
- [ ] *Optional follow-up:* Remove 43 unused template UI packages from `package.json` + add `typescript` devDependency when online

---

## Phase 6 — Developer Experience, CI/CD & Deployment ✅ (Completed)
- [x] Backend Dockerfile + Alembic boot entrypoint, frontend multi-stage Nginx Dockerfile, sample APIs Dockerfile
- [x] Full-stack `docker-compose.yml` (PostgreSQL 16, Redis 7, backend, frontend, 3 sample APIs with healthchecks)
- [x] GitHub Actions CI (`.github/workflows/ci.yml`: Pytest, Alembic SQLite roundtrip + PG DDL check, Vite build, Compose validation)
- [x] Deployment & production security guide (`DEPLOYMENT.md`)
- [x] UI polish fixes (high-contrast dark-mode `Switch`, `DialogOverlay` `forwardRef`, `API Sentinel` branding, `Live only` layout)

---

## Optional Future Enhancements (Post-v1 Backlog)
- OpenTelemetry distributed tracing exporter
- WebSocket / SSE live dashboard updates
- Webhook / SMTP / Slack alert delivery workers
- Real TOTP 2FA enrollment and verification
- Prune 43 unused template npm dependencies and add `typescript` devDependency for `tsc --noEmit` in CI
- Live Redis container execution smoke test once Docker Desktop is started
