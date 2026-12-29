from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db, utcnow
from app.models.api import API
from app.models.health_check import HealthCheck
from app.models.log import Log
from app.models.user import User
from app.schemas.api import APICreate, APIOut, APIUpdate
from app.schemas.health_check import HealthCheckHistoryResponse, HealthCheckOut
from app.services.proxy_service import probe_health

router = APIRouter(prefix="/apis", tags=["apis"])


@router.get("", response_model=list[APIOut])
def list_apis(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    apis = (
        db.query(API)
        .filter(API.created_by == current_user.id)
        .order_by(API.created_at.desc())
        .all()
    )
    if not apis:
        return []

    api_ids = [a.id for a in apis]
    counts = dict(
        db.query(Log.api_id, func.count(Log.id))
        .filter(Log.api_id.in_(api_ids))
        .group_by(Log.api_id)
        .all()
    )
    result = []
    for api in apis:
        out = APIOut.model_validate(api)
        out.total_requests = counts.get(api.id, 0)
        result.append(out)
    return result


@router.post("", response_model=APIOut, status_code=201)
def create_api(
    payload: APICreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api = API(
        name=payload.name.strip(),
        base_url=payload.base_url,
        description=payload.description.strip() if payload.description else None,
        health_check_path=payload.health_check_path,
        timeout_seconds=payload.timeout_seconds,
        rate_limit_rpm=payload.rate_limit_rpm,
        created_by=current_user.id,
    )
    db.add(api)
    db.commit()
    db.refresh(api)
    out = APIOut.model_validate(api)
    out.total_requests = 0
    return out


@router.put("/{api_id}", response_model=APIOut)
def update_api(
    api_id: int,
    payload: APIUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api = (
        db.query(API)
        .filter(API.id == api_id, API.created_by == current_user.id)
        .first()
    )
    if not api:
        raise HTTPException(status_code=404, detail="API not found")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(api, field, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(api)
    total = db.query(func.count(Log.id)).filter(Log.api_id == api.id).scalar() or 0
    out = APIOut.model_validate(api)
    out.total_requests = total
    return out


@router.delete("/{api_id}", status_code=204)
def delete_api(
    api_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api = (
        db.query(API)
        .filter(API.id == api_id, API.created_by == current_user.id)
        .first()
    )
    if not api:
        raise HTTPException(status_code=404, detail="API not found")
    db.delete(api)
    db.commit()


@router.post("/{api_id}/health-check", response_model=HealthCheckOut, status_code=201)
async def run_health_check(
    api_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Run an active availability probe against the API's health endpoint."""
    api = (
        db.query(API)
        .filter(API.id == api_id, API.created_by == current_user.id)
        .first()
    )
    if not api:
        raise HTTPException(status_code=404, detail="API not found")

    result = await probe_health(
        base_url=api.base_url,
        health_check_path=api.health_check_path,
        timeout_seconds=min(float(api.timeout_seconds or 5.0), 15.0),
    )

    hc = HealthCheck(
        api_id=api.id,
        status_code=result.status_code,
        response_time_ms=result.response_time_ms,
        is_healthy=result.is_healthy,
        error_message=result.error_message,
        checked_at=utcnow(),
    )
    db.add(hc)
    db.commit()
    db.refresh(hc)
    return hc


@router.get("/{api_id}/health-checks", response_model=HealthCheckHistoryResponse)
def get_health_checks(
    api_id: int,
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return active health-check history and availability percentage for an API."""
    api = (
        db.query(API)
        .filter(API.id == api_id, API.created_by == current_user.id)
        .first()
    )
    if not api:
        raise HTTPException(status_code=404, detail="API not found")

    total_checks = (
        db.query(func.count(HealthCheck.id))
        .filter(HealthCheck.api_id == api.id)
        .scalar()
        or 0
    )
    healthy_checks = (
        db.query(func.count(HealthCheck.id))
        .filter(HealthCheck.api_id == api.id, HealthCheck.is_healthy.is_(True))
        .scalar()
        or 0
    )
    availability = (
        round((healthy_checks / total_checks) * 100.0, 2) if total_checks > 0 else 0.0
    )
    checks = (
        db.query(HealthCheck)
        .filter(HealthCheck.api_id == api.id)
        .order_by(HealthCheck.checked_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "api_id": api.id,
        "availability_percent": availability,
        "total_checks": total_checks,
        "checks": checks,
    }
