# Sample Upstream APIs (Phase 2)

Three standalone FastAPI microservices for testing **real reverse-proxy traffic**, genuine latency measurement, HTTP error tracking, and active health checks through **API Sentinel**.

## Start the Services

Open three terminals inside `sample_apis/` (with FastAPI & Uvicorn installed):

```bash
uvicorn users_service:app --port 8001
uvicorn orders_service:app --port 8002
uvicorn payments_service:app --port 8003
```

## Enable Local Development Allowlist in API Sentinel

By default, API Sentinel **blocks** loopback and private IPs to prevent SSRF. To test against local sample APIs in development, set these in `backend/.env`:

```env
ENVIRONMENT=development
GATEWAY_ALLOW_LOCAL_IN_DEV=true
GATEWAY_ALLOWED_LOCAL_HOSTS=localhost,127.0.0.1
```

*(This allowlist is unconditionally ignored when `ENVIRONMENT=production`.)*

## Register & Route Traffic Through the Gateway

1. Register each service in the dashboard (`APIs` page):
   - Users Service: `http://127.0.0.1:8001` (health path `/health`)
   - Orders Service: `http://127.0.0.1:8002` (health path `/health`)
   - Payments Service: `http://127.0.0.1:8003` (health path `/health`)
2. Send authenticated requests through API Sentinel (replace `<TOKEN>` and `<API_ID>`):

```bash
# Real GET proxied request
curl -H "Authorization: Bearer <TOKEN>" http://localhost:8000/gateway/<API_ID>/users

# Real POST proxied request
curl -X POST -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"name":"Charlie","role":"tester"}' \
  http://localhost:8000/gateway/<API_ID>/users

# Real slow request (measures actual ~300ms latency)
curl -H "Authorization: Bearer <TOKEN>" "http://localhost:8000/gateway/<ORDERS_ID>/orders/slow?delay_ms=300"

# Real HTTP 500 error (increments error rate & risk score)
curl -H "Authorization: Bearer <TOKEN>" http://localhost:8000/gateway/<PAYMENTS_ID>/payments/fail
```

3. Open **Request Logs** and **Dashboard** in the UI — gateway hits are tagged `GATEWAY` with real upstream status codes and `perf_counter()` latency.
4. Click the **View Details** icon on any API to run an active **Health Check** and view availability %.
