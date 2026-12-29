from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class LogOut(BaseModel):
    id: int
    api_id: int
    api_key_id: Optional[int] = None
    endpoint: str
    method: str
    status_code: int
    response_time: int
    ip_address: str
    region: str
    risk_score: float
    risk_reason: Optional[str] = "Normal"
    is_simulated: bool = False
    source: str = "direct"
    timestamp: datetime

    model_config = {"from_attributes": True}


class LogsResponse(BaseModel):
    logs: list[LogOut]
    total: int
