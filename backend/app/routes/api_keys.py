from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.security import generate_raw_api_key
from app.database import get_db, utcnow
from app.models.api import API
from app.models.api_key import APIKey
from app.models.user import User
from app.schemas.api_key import (
    APIKeyCreate,
    APIKeyCreatedResponse,
    APIKeyOut,
    APIKeyUpdate,
)

router = APIRouter(prefix="/api-keys", tags=["api-keys"])


def _to_out(key: APIKey, api_name: Optional[str] = None) -> APIKeyOut:
    return APIKeyOut(
        id=key.id,
        user_id=key.user_id,
        api_id=key.api_id,
        api_name=api_name or (key.api.name if key.api else None),
        name=key.name,
        key_prefix=key.key_prefix,
        rate_limit_rpm=key.rate_limit_rpm,
        is_active=key.is_active,
        last_used_at=key.last_used_at,
        expires_at=key.expires_at,
        created_at=key.created_at,
    )


@router.get("", response_model=list[APIKeyOut])
def list_api_keys(
    api_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(APIKey).filter(APIKey.user_id == current_user.id)
    if api_id is not None:
        query = query.filter(APIKey.api_id == api_id)
    keys = query.order_by(APIKey.created_at.desc()).all()
    return [_to_out(k) for k in keys]


@router.post("", response_model=APIKeyCreatedResponse, status_code=201)
def create_api_key(
    payload: APIKeyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api = (
        db.query(API)
        .filter(API.id == payload.api_id, API.created_by == current_user.id)
        .first()
    )
    if not api:
        raise HTTPException(status_code=404, detail="API not found")

    raw_key, key_prefix, key_hash = generate_raw_api_key()
    expires_at = (
        utcnow() + timedelta(days=payload.expires_in_days)
        if payload.expires_in_days is not None
        else None
    )

    api_key = APIKey(
        user_id=current_user.id,
        api_id=api.id,
        name=payload.name.strip(),
        key_prefix=key_prefix,
        key_hash=key_hash,
        rate_limit_rpm=payload.rate_limit_rpm,
        is_active=True,
        expires_at=expires_at,
        created_at=utcnow(),
    )
    db.add(api_key)
    db.commit()
    db.refresh(api_key)

    out = _to_out(api_key, api_name=api.name)
    return APIKeyCreatedResponse(**out.model_dump(), raw_key=raw_key)


@router.patch("/{key_id}", response_model=APIKeyOut)
def update_api_key(
    key_id: int,
    payload: APIKeyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api_key = (
        db.query(APIKey)
        .filter(APIKey.id == key_id, APIKey.user_id == current_user.id)
        .first()
    )
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(api_key, field, value.strip() if isinstance(value, str) else value)

    db.commit()
    db.refresh(api_key)
    return _to_out(api_key)


@router.post("/{key_id}/rotate", response_model=APIKeyCreatedResponse)
def rotate_api_key(
    key_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api_key = (
        db.query(APIKey)
        .filter(APIKey.id == key_id, APIKey.user_id == current_user.id)
        .first()
    )
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    raw_key, key_prefix, key_hash = generate_raw_api_key()
    api_key.key_prefix = key_prefix
    api_key.key_hash = key_hash
    api_key.is_active = True
    api_key.last_used_at = None
    db.commit()
    db.refresh(api_key)

    out = _to_out(api_key)
    return APIKeyCreatedResponse(
        **out.model_dump(),
        raw_key=raw_key,
        message="API key rotated. Copy this new key now — the old key is immediately invalid.",
    )


@router.delete("/{key_id}", status_code=204)
def delete_api_key(
    key_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api_key = (
        db.query(APIKey)
        .filter(APIKey.id == key_id, APIKey.user_id == current_user.id)
        .first()
    )
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    db.delete(api_key)
    db.commit()
