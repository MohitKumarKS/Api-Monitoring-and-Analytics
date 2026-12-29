import hmac
from dataclasses import dataclass
from datetime import timezone
from typing import Optional

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.security import decode_token, hash_api_key
from app.database import utcnow
from app.models.api import API
from app.models.api_key import APIKey
from app.models.user import User


@dataclass(frozen=True)
class GatewayCaller:
    api: API
    user: User
    api_key: Optional[APIKey] = None


def _is_expired(expires_at) -> bool:
    if expires_at is None:
        return False
    now = utcnow()
    # SQLite returns naive datetimes; normalize to UTC before comparing
    exp = expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=timezone.utc)
    return exp <= now


def resolve_gateway_caller(api_id: int, request: Request, db: Session) -> GatewayCaller:
    """
    Authenticate a gateway caller using either:
      1. X-API-Key header (per-API hashed key with revocation & expiry checks), OR
      2. Authorization: Bearer <JWT> (must own the target API).
    """
    raw_api_key = request.headers.get("x-api-key")
    if raw_api_key is not None:
        raw_api_key = raw_api_key.strip()
        if not raw_api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key",
            )
        candidate_hash = hash_api_key(raw_api_key)
        api_key = db.query(APIKey).filter(APIKey.key_hash == candidate_hash).first()
        if not api_key or not hmac.compare_digest(api_key.key_hash, candidate_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key",
            )
        if not api_key.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="API key has been revoked",
            )
        if _is_expired(api_key.expires_at):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="API key has expired",
            )
        if api_key.api_id != api_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="API key is not authorized for this API",
            )
        api = db.query(API).filter(API.id == api_key.api_id).first()
        user = db.query(User).filter(User.id == api_key.user_id).first()
        if not api or not user:
            raise HTTPException(status_code=404, detail="API not found")
        return GatewayCaller(api=api, user=user, api_key=api_key)

    # Fallback: Bearer JWT owner authentication
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        payload = decode_token(token)
        if not payload:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
            )
        try:
            user_id = int(payload.get("sub"))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token subject",
            )
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )
        api = (
            db.query(API)
            .filter(API.id == api_id, API.created_by == user.id)
            .first()
        )
        if not api:
            raise HTTPException(status_code=404, detail="API not found")
        return GatewayCaller(api=api, user=user, api_key=None)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication credentials were not provided",
    )
