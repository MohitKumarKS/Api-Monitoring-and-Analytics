import csv
import io
import random
import time
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.config import config
from app.core.deps import get_current_user
from app.database import get_db, utcnow
from app.models.api import API
from app.models.log import Log
from app.models.settings import Settings
from app.models.user import User
from app.schemas.log import LogsResponse
from app.services.rate_limiter import compute_risk, maybe_create_alert

router = APIRouter(prefix="/logs", tags=["logs"])

SIMULATE_ENDPOINTS = [
    "/api/users", "/api/users/123", "/api/orders", "/api/orders/789",
    "/api/products", "/api/products/456", "/api/auth/login",
    "/api/auth/refresh", "/api/payments", "/api/payments/confirm",
]
SIMULATE_METHODS = ["GET", "GET", "GET", "POST", "POST", "PUT", "DELETE"]
SIMULATE_STATUSES = [200, 200, 200, 200, 201, 201, 204, 400, 401, 404, 500]
SIMULATE_REGIONS = ["US-East", "US-West", "EU-West", "AP-South", "AP-East"]


def _extract_client_ip(request: Request) -> str:
    if config.TRUST_PROXY_HEADERS:
        forwarded_for = request.headers.get("x-forwarded-for", "")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


def _apply_log_filters(
    query,
    search: Optional[str],
    method: Optional[str],
    status_group: Optional[str],
    api_id: Optional[int] = None,
):
    if api_id is not None:
        query = query.filter(Log.api_id == api_id)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (Log.endpoint.ilike(term)) | (Log.ip_address.ilike(term))
        )
    if method and method.lower() != "all":
        query = query.filter(Log.method == method.upper())
    if status_group and status_group.lower() != "all":
        if status_group == "2xx":
            query = query.filter(Log.status_code >= 200, Log.status_code < 300)
        elif status_group == "3xx":
            query = query.filter(Log.status_code >= 300, Log.status_code < 400)
        elif status_group == "4xx":
            query = query.filter(Log.status_code >= 400, Log.status_code < 500)
        elif status_group == "5xx":
            query = query.filter(Log.status_code >= 500)
    return query


@router.get("", response_model=LogsResponse)
def list_logs(
    search: Optional[str] = Query(None),
    method: Optional[str] = Query(None),
    status_group: Optional[str] = Query(None),
    api_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_api_ids = [
        a.id for a in db.query(API.id).filter(API.created_by == current_user.id).all()
    ]
    if not user_api_ids:
        return {"logs": [], "total": 0}
    if api_id is not None and api_id not in user_api_ids:
        return {"logs": [], "total": 0}

    query = db.query(Log).filter(Log.api_id.in_(user_api_ids))
    query = _apply_log_filters(query, search, method, status_group, api_id)

    total = query.count()
    logs = (
        query.order_by(desc(Log.timestamp))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {"logs": logs, "total": total}


@router.get("/export")
def export_logs(
    search: Optional[str] = Query(None),
    method: Optional[str] = Query(None),
    status_group: Optional[str] = Query(None),
    api_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_api_ids = [
        a.id for a in db.query(API.id).filter(API.created_by == current_user.id).all()
    ]
    if api_id is not None and api_id not in user_api_ids:
        user_api_ids = []

    if user_api_ids:
        query = db.query(Log).filter(Log.api_id.in_(user_api_ids))
        query = _apply_log_filters(query, search, method, status_group, api_id)
        logs = query.order_by(desc(Log.timestamp)).limit(5000).all()
    else:
        logs = []

    def generate():
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "ID", "API ID", "Timestamp", "Endpoint", "Method", "Status",
            "Response Time (ms)", "IP Address", "Region", "Risk Score",
            "Risk Reason", "Source", "Simulated",
        ])
        yield output.getvalue()
        output.seek(0)
        output.truncate(0)
        for log in logs:
            writer.writerow([
                log.id,
                log.api_id,
                log.timestamp.isoformat() if log.timestamp else "",
                log.endpoint,
                log.method,
                log.status_code,
                log.response_time,
                log.ip_address,
                log.region,
                f"{log.risk_score:.1f}",
                log.risk_reason or "Normal",
                log.source or "direct",
                "yes" if log.is_simulated else "no",
            ])
            yield output.getvalue()
            output.seek(0)
            output.truncate(0)

    return StreamingResponse(
        generate(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=api_logs.csv"},
    )


@router.post("/simulate-traffic")
def simulate_traffic(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate explicitly marked synthetic demo traffic (is_simulated=True)."""
    user_apis = db.query(API).filter(API.created_by == current_user.id).all()
    if not user_apis:
        return {"message": "No APIs found. Add an API first.", "count": 0}

    now = utcnow()
    new_logs = []
    for _ in range(50):
        api = random.choice(user_apis)
        status_code = random.choice(SIMULATE_STATUSES)
        rt = random.randint(30, 800)
        ip = f"10.{random.randint(0, 5)}.{random.randint(0, 255)}.{random.randint(1, 254)}"
        risk_score = round(random.uniform(0, 85), 2)
        if risk_score >= 70:
            risk_reason = "Simulated high-risk spike"
        elif risk_score >= 30:
            risk_reason = "Simulated elevated risk"
        else:
            risk_reason = "Simulated normal traffic"

        ts = now - timedelta(seconds=random.randint(0, 900))
        new_logs.append(
            Log(
                api_id=api.id,
                endpoint=random.choice(SIMULATE_ENDPOINTS),
                method=random.choice(SIMULATE_METHODS),
                status_code=status_code,
                response_time=rt,
                ip_address=ip,
                region=random.choice(SIMULATE_REGIONS),
                risk_score=risk_score,
                risk_reason=risk_reason,
                is_simulated=True,
                source="simulated",
                timestamp=ts,
            )
        )

    db.add_all(new_logs)
    db.commit()
    return {
        "message": "Synthetic demo traffic generated successfully",
        "count": len(new_logs),
        "simulated": True,
    }


@router.get("/protected-api")
def protected_api_demo(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Demo endpoint protected by the real rule-based risk & rate limiter.
    Measures genuine handler execution duration using time.perf_counter().
    """
    start = time.perf_counter()
    ip = _extract_client_ip(request)

    first_api = (
        db.query(API)
        .filter(API.created_by == current_user.id)
        .order_by(API.id.asc())
        .first()
    )
    if not first_api:
        raise HTTPException(
            status_code=400,
            detail="Register at least one API before testing the protected endpoint.",
        )

    user_settings = (
        db.query(Settings).filter(Settings.user_id == current_user.id).first()
    )
    block_threshold = (
        user_settings.alert_threshold if user_settings else config.RISK_BLOCK_THRESHOLD
    )
    warning_threshold = min(config.RISK_WARNING_THRESHOLD, max(0.0, block_threshold - 1))
    alerts_enabled = user_settings.alerts_enabled if user_settings else True

    risk_score, risk_reason = compute_risk(db, first_api.id, ip, status_code=200)
    is_blocked = risk_score >= block_threshold
    is_warning = not is_blocked and risk_score >= warning_threshold
    status_code = 429 if is_blocked else 200
    elapsed_ms = max(1, int((time.perf_counter() - start) * 1000))

    log = Log(
        api_id=first_api.id,
        endpoint="/logs/protected-api",
        method="GET",
        status_code=status_code,
        response_time=elapsed_ms,
        ip_address=ip,
        region="Direct",
        risk_score=risk_score,
        risk_reason=risk_reason,
        is_simulated=False,
        source="protected_demo",
        timestamp=utcnow(),
    )
    db.add(log)
    db.commit()

    if is_blocked or is_warning:
        maybe_create_alert(
            db=db,
            risk_score=risk_score,
            risk_reason=risk_reason,
            api_name=first_api.name,
            ip_address=ip,
            user_id=current_user.id,
            api_id=first_api.id,
            warning_threshold=warning_threshold,
            block_threshold=block_threshold,
            alerts_enabled=alerts_enabled,
        )

    if is_blocked:
        return JSONResponse(
            status_code=429,
            content={
                "status": "BLOCKED",
                "message": "Request blocked by Smart Rate Limiter",
                "risk_score": risk_score,
                "risk_reason": risk_reason,
                "response_time_ms": elapsed_ms,
                "tip": "Too many requests from your IP. Try again later.",
            },
        )
    if is_warning:
        return {
            "status": "WARNING",
            "message": "Request allowed but flagged",
            "risk_score": risk_score,
            "risk_reason": risk_reason,
            "response_time_ms": elapsed_ms,
            "tip": "Slow down — elevated risk detected.",
        }
    return {
        "status": "ALLOWED",
        "message": "Request passed rate limiter",
        "risk_score": risk_score,
        "risk_reason": risk_reason,
        "response_time_ms": elapsed_ms,
        "tip": "All clear. Normal traffic.",
    }
