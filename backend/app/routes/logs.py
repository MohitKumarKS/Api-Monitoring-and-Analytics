import csv
import io
import random
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse, JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import get_db
from app.models.log import Log
from app.models.api import API
from app.models.user import User
from app.schemas.log import LogsResponse, LogOut
from app.core.deps import get_current_user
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
SIMULATE_RISK_REASONS = [
    "Normal", "Normal", "Normal", "Elevated request rate",
    "Multiple failed requests", "High request frequency",
    "Repeated failed requests", "Unusual traffic spike", "Burst spike detected",
]


@router.get("", response_model=LogsResponse)
def list_logs(
    search: Optional[str] = Query(None),
    method: Optional[str] = Query(None),
    status_group: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_api_ids = [a.id for a in db.query(API.id).filter(API.created_by == current_user.id).all()]
    query = db.query(Log).filter(Log.api_id.in_(user_api_ids))

    if search:
        query = query.filter(
            (Log.endpoint.ilike(f"%{search}%")) | (Log.ip_address.ilike(f"%{search}%"))
        )
    if method and method != "all":
        query = query.filter(Log.method == method.upper())
    if status_group and status_group != "all":
        if status_group == "2xx":
            query = query.filter(Log.status_code >= 200, Log.status_code < 300)
        elif status_group == "4xx":
            query = query.filter(Log.status_code >= 400, Log.status_code < 500)
        elif status_group == "5xx":
            query = query.filter(Log.status_code >= 500)

    total = query.count()
    logs = query.order_by(desc(Log.timestamp)).offset((page - 1) * page_size).limit(page_size).all()
    return {"logs": logs, "total": total}


@router.get("/export")
def export_logs(
    search: Optional[str] = Query(None),
    method: Optional[str] = Query(None),
    status_group: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_api_ids = [a.id for a in db.query(API.id).filter(API.created_by == current_user.id).all()]
    query = db.query(Log).filter(Log.api_id.in_(user_api_ids))

    if search:
        query = query.filter(
            (Log.endpoint.ilike(f"%{search}%")) | (Log.ip_address.ilike(f"%{search}%"))
        )
    if method and method != "all":
        query = query.filter(Log.method == method.upper())
    if status_group and status_group != "all":
        if status_group == "2xx":
            query = query.filter(Log.status_code >= 200, Log.status_code < 300)
        elif status_group == "4xx":
            query = query.filter(Log.status_code >= 400, Log.status_code < 500)
        elif status_group == "5xx":
            query = query.filter(Log.status_code >= 500)

    logs = query.order_by(desc(Log.timestamp)).limit(5000).all()

    def generate():
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["ID", "Timestamp", "Endpoint", "Method", "Status", "Response Time (ms)",
                         "IP Address", "Region", "Risk Score", "Risk Reason"])
        yield output.getvalue()
        output.seek(0)
        output.truncate(0)
        for log in logs:
            writer.writerow([
                log.id,
                log.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                log.endpoint,
                log.method,
                log.status_code,
                log.response_time,
                log.ip_address,
                log.region,
                f"{log.risk_score:.1f}",
                log.risk_reason or "Normal",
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
    user_apis = db.query(API).filter(API.created_by == current_user.id).all()
    if not user_apis:
        return {"message": "No APIs found. Add an API first.", "count": 0}

    new_logs = []
    # Generate 50 realistic logs spread over last 15 minutes
    for _ in range(50):
        api = random.choice(user_apis)
        status = random.choice(SIMULATE_STATUSES)
        rt = random.randint(30, 800)
        ip = f"10.{random.randint(0, 5)}.{random.randint(0, 255)}.{random.randint(1, 254)}"
        risk_score = round(random.uniform(0, 85), 2)
        risk_reason = random.choice(SIMULATE_RISK_REASONS)
        # Assign consistent reason based on score
        if risk_score >= 70:
            risk_reason = random.choice(["Unusual traffic spike", "Repeated failed requests", "Burst spike detected"])
        elif risk_score >= 30:
            risk_reason = random.choice(["High request frequency", "Multiple failed requests", "Elevated request rate"])
        else:
            risk_reason = "Normal"

        ts = datetime.utcnow() - timedelta(seconds=random.randint(0, 900))
        log = Log(
            api_id=api.id,
            endpoint=random.choice(SIMULATE_ENDPOINTS),
            method=random.choice(SIMULATE_METHODS),
            status_code=status,
            response_time=rt,
            ip_address=ip,
            region=random.choice(SIMULATE_REGIONS),
            risk_score=risk_score,
            risk_reason=risk_reason,
            timestamp=ts,
        )
        new_logs.append(log)

    db.add_all(new_logs)
    db.commit()
    return {"message": "Traffic simulated successfully", "count": len(new_logs)}


@router.get("/protected-api")
def protected_api_demo(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Demo endpoint that goes through the real rate limiter.
    Hit it repeatedly to see it escalate from Allowed → Warning → Blocked.
    """
    ip = request.client.host if request.client else "127.0.0.1"

    # Use first API of the user as the target, or a virtual one
    first_api = db.query(API).filter(API.created_by == current_user.id).first()
    api_id = first_api.id if first_api else 0
    api_name = first_api.name if first_api else "Demo API"

    risk_score, risk_reason = compute_risk(db, api_id, ip, status_code=200)

    # Log this request
    log = Log(
        api_id=api_id,
        endpoint="/protected-api",
        method="GET",
        status_code=200 if risk_score < 70 else 429,
        response_time=random.randint(10, 80),
        ip_address=ip,
        region="Local",
        risk_score=risk_score,
        risk_reason=risk_reason,
        timestamp=datetime.utcnow(),
    )
    db.add(log)
    db.commit()

    if risk_score >= 70:
        maybe_create_alert(db, risk_score, risk_reason, api_name, ip)
        return JSONResponse(
            status_code=429,
            content={
                "status": "BLOCKED",
                "message": "Request blocked by Smart Rate Limiter",
                "risk_score": risk_score,
                "risk_reason": risk_reason,
                "tip": "Too many requests from your IP. Try again later.",
            },
        )
    elif risk_score >= 30:
        maybe_create_alert(db, risk_score, risk_reason, api_name, ip)
        return {
            "status": "WARNING",
            "message": "Request allowed but flagged",
            "risk_score": risk_score,
            "risk_reason": risk_reason,
            "tip": "Slow down — elevated risk detected.",
        }
    else:
        return {
            "status": "ALLOWED",
            "message": "Request passed rate limiter",
            "risk_score": risk_score,
            "risk_reason": risk_reason,
            "tip": "All clear. Normal traffic.",
        }
