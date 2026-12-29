from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models.api import API
from app.models.log import Log
from app.models.user import User
from app.schemas.api import APICreate, APIOut, APIUpdate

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
