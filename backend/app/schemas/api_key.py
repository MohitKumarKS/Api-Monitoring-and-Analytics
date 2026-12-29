from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class APIKeyCreate(BaseModel):
    api_id: int
    name: str = Field(..., min_length=1, max_length=120)
    rate_limit_rpm: int = Field(60, ge=1, le=10000)
    expires_in_days: Optional[int] = Field(None, ge=1, le=3650)


class APIKeyUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    rate_limit_rpm: Optional[int] = Field(None, ge=1, le=10000)
    is_active: Optional[bool] = None


class APIKeyOut(BaseModel):
    id: int
    user_id: int
    api_id: int
    api_name: Optional[str] = None
    name: str
    key_prefix: str
    rate_limit_rpm: int
    is_active: bool
    last_used_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class APIKeyCreatedResponse(APIKeyOut):
    raw_key: str
    message: str = "Store this API key securely. It will not be shown again."
