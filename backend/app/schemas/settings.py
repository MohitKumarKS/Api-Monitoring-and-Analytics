from pydantic import BaseModel
from typing import Optional


class SettingsOut(BaseModel):
    id: int
    user_id: int
    email_notifications: bool
    slack_notifications: bool
    alerts_enabled: bool
    two_factor_auth: bool
    alert_threshold: float

    model_config = {"from_attributes": True}


class SettingsUpdate(BaseModel):
    email_notifications: Optional[bool] = None
    slack_notifications: Optional[bool] = None
    alerts_enabled: Optional[bool] = None
    two_factor_auth: Optional[bool] = None
    alert_threshold: Optional[float] = None
