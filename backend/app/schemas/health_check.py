from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class HealthCheckOut(BaseModel):
    id: int
    api_id: int
    status_code: Optional[int] = None
    response_time_ms: int
    is_healthy: bool
    error_message: Optional[str] = None
    checked_at: datetime

    model_config = {"from_attributes": True}


class HealthCheckHistoryResponse(BaseModel):
    api_id: int
    availability_percent: float
    total_checks: int
    checks: list[HealthCheckOut]
