from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class AlertOut(BaseModel):
    id: int
    user_id: int
    api_id: Optional[int] = None
    ip_address: Optional[str] = None
    type: str
    title: str
    message: str
    severity: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertStats(BaseModel):
    critical: int
    warnings: int
    resolved: int
    info: int
