from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class AlertOut(BaseModel):
    id: int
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
