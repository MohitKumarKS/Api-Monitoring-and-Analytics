from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class APICreate(BaseModel):
    name: str
    base_url: str
    description: Optional[str] = None


class APIUpdate(BaseModel):
    name: Optional[str] = None
    base_url: Optional[str] = None
    description: Optional[str] = None


class APIOut(BaseModel):
    id: int
    name: str
    base_url: str
    description: Optional[str]
    created_by: int
    created_at: datetime
    total_requests: int = 0

    model_config = {"from_attributes": True}
