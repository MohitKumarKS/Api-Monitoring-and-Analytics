from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class LogOut(BaseModel):
    id: int
    api_id: int
    endpoint: str
    method: str
    status_code: int
    response_time: int
    ip_address: str
    region: str
    risk_score: float
    risk_reason: Optional[str] = "Normal"
    timestamp: datetime

    model_config = {"from_attributes": True}


class LogsResponse(BaseModel):
    logs: list[LogOut]
    total: int
