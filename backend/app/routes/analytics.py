from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.services.analytics import get_analytics_data

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("")
def analytics(
    time_range: str = Query("7d", pattern="^(1h|24h|7d|30d)$"),
    include_simulated: bool = Query(True),
    api_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_analytics_data(
        db,
        current_user.id,
        time_range=time_range,
        include_simulated=include_simulated,
        api_id=api_id,
    )
