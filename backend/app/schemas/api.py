from datetime import datetime
from typing import Optional
from urllib.parse import urlparse
from pydantic import BaseModel, Field, field_validator


def _validate_http_url(value: str) -> str:
    cleaned = value.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("base_url must be a valid http:// or https:// URL")
    return cleaned


class APICreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    base_url: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=1000)

    @field_validator("base_url")
    @classmethod
    def check_url(cls, v: str) -> str:
        return _validate_http_url(v)


class APIUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    base_url: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=1000)

    @field_validator("base_url")
    @classmethod
    def check_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return _validate_http_url(v)


class APIOut(BaseModel):
    id: int
    name: str
    base_url: str
    description: Optional[str]
    created_by: int
    created_at: datetime
    total_requests: int = 0

    model_config = {"from_attributes": True}
