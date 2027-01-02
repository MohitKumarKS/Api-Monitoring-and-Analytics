# Deployment Guide — API Sentinel

This guide covers running **API Sentinel** with Docker Compose locally and deploying safely to production.

---

## 1. Local Full-Stack Startup (Docker Compose)

Starts **PostgreSQL 16**, **Redis 7**, all **3 sample upstream APIs**, the **FastAPI backend** (auto-running Alembic migrations on boot), and the **Nginx-served React frontend**:

```bash
docker compose up --build
```

Services:
| Service | URL |
|---------|-----|
| Frontend Dashboard | http://localhost:5173 |
| Backend API & Swagger | http://localhost:8000 / http://localhost:8000/docs |
| Health Probe | http://localhost:8000/health |
| Sample Users API | http://localhost:8001 |
| Sample Orders API | http://localhost:8002 |
| Sample Payments API | http://localhost:8003 |

Inside Docker Compose, register upstream APIs using service hostnames:
- `http://users-api:8001`
- `http://orders-api:8002`
- `http://payments-api:8003`

To stop:
```bash
docker compose down          # keeps PostgreSQL volume
docker compose down -v       # removes PostgreSQL volume (DESTRUCTIVE)
```

---

## 2. Production Security Checklist

Before exposing API Sentinel to the internet:

- [ ] Set `ENVIRONMENT=production` (enforces startup rejection of weak secrets, wildcard CORS, and dev local allowlists).
- [ ] Generate a strong 32+ character `SECRET_KEY`:
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(48))"
  ```
- [ ] Use a strong unique `POSTGRES_PASSWORD` and disable public exposure of ports `5432` and `6379`.
- [ ] Set explicit `CORS_ORIGINS=https://your-dashboard.example.com` (never `*`).
- [ ] Keep `AUTO_CREATE_TABLES=false`; apply schema changes strictly via `alembic upgrade head`.
- [ ] Keep `GATEWAY_ALLOW_LOCAL_IN_DEV=false` and `GATEWAY_ALLOWED_LOCAL_HOSTS=` empty in production.
- [ ] Choose `REDIS_FAILURE_POLICY` intentionally:
  - `db_fallback` — keeps rate limiting active via PostgreSQL during Redis outages (higher DB load).
  - `fail_closed` — returns HTTP `503` when Redis is unreachable (strictest protection).
  - `fail_open` — prioritizes availability over limiting (emits warnings).
- [ ] Terminate TLS at a reverse proxy (Nginx / Caddy / Cloudflare) and set `TRUST_PROXY_HEADERS=true` **only** when the backend is unreachable directly from the internet.
- [ ] Do **not** deploy the `sample_apis/` containers in production.
- [ ] Schedule automated PostgreSQL backups (`pg_dump`) and monitor `GET /health`.

---

## 3. Verifying Live Redis Rate Limiting

Once Docker Compose (or a local Redis server on `127.0.0.1:6379`) is running:
1. Check `GET /health` → confirm `"redis": "ok"`.
2. Send a request through `/gateway/{api_id}/...` → confirm response header `X-RateLimit-Backend: redis`.
3. Exceed `rate_limit_rpm` → confirm HTTP `429` with `Retry-After` header.
