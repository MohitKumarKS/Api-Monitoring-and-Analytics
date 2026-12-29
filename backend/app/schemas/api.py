from datetime import datetime
from typing import Optional
from urllib.parse import urlparse
from pydantic import BaseModel, Field, field_validator


def _validate_http_url(value: str) -> str:
    cleaned = value.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("base_url must be a valid http:// or https:// URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("base_url must not contain embedded credentials")
    return cleaned


def _validate_health_path(value: str) -> str:
    cleaned = value.strip() or "/health"
    if not cleaned.startswith("/"):
        cleaned = "/" + cleaned
    if ".." in cleaned.split("/") or "://" in cleaned or "\\" in cleaned:
        raise ValueError("health_check_path must be a safe relative path")
    return cleaned


class APICreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    base_url: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=1000)
    health_check_path: str = Field("/health", max_length=255)
    timeout_seconds: float = Field(10.0, gt=0, le=60)
    rate_limit_rpm: int = Field(120, ge=1, le=100000)

    @field_validator("base_url")
    @classmethod
    def check_url(cls, v: str) -> str:
        return _validate_http_url(v)

    @field_validator("health_check_path")
    @classmethod
    def check_health_path(cls, v: str) -> str:
        return _validate_health_path(v)


class APIUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    base_url: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=1000)
    health_check_path: Optional[str] = Field(None, max_length=255)
    timeout_seconds: Optional[float] = Field(None, gt=0, le=60)
    rate_limit_rpm: Optional[int] = Field(None, ge=1, le=100000)

    @field_validator("base_url")
    @classmethod
    def check_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return _validate_http_url(v)

    @field_validator("health_check_path")
    @classmethod
    def check_health_path(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return _validate_health_path(v)


class APIOut(BaseModel):
    id: int
    name: str
    base_url: str
    description: Optional[str]
    health_check_path: str = "/health"
    timeout_seconds: float = 10.0
    rate_limit_rpm: int = 120
    created_by: int
    created_at: datetime
    total_requests: int = 0

    model_config = {"from_attributes": True}
