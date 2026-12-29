import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import config
from app.database import Base, engine, SessionLocal
from app.models import User, API, APIKey, Log, Alert, Settings, HealthCheck  # noqa: F401
from app.routes import auth, apis, api_keys, logs, dashboard, analytics, alerts, settings, gateway
from app.services.redis_limiter import check_redis_health

logger = logging.getLogger("api_sentinel")

if config.AUTO_CREATE_TABLES:
    Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="API Sentinel",
    version="2.1.0",
    description="API Gateway, Observability, and Traffic Security Platform",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred."},
    )


app.include_router(auth.router)
app.include_router(apis.router)
app.include_router(api_keys.router)
app.include_router(logs.router)
app.include_router(dashboard.router)
app.include_router(analytics.router)
app.include_router(alerts.router)
app.include_router(settings.router)
app.include_router(gateway.router)


@app.get("/health", tags=["health"])
def health():
    db_ok = False
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            db_ok = True
    except SQLAlchemyError:
        db_ok = False

    redis_status = check_redis_health()
    redis_critical = (
        config.REDIS_FAILURE_POLICY == "fail_closed" and redis_status == "unavailable"
    )
    overall_ok = db_ok and not redis_critical
    payload = {
        "status": "ok" if overall_ok else "degraded",
        "version": app.version,
        "environment": config.ENVIRONMENT,
        "database": db_ok,
        "redis": redis_status,
        "redis_failure_policy": config.REDIS_FAILURE_POLICY,
    }
    return JSONResponse(status_code=200 if overall_ok else 503, content=payload)
