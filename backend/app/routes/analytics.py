from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.services.analytics import get_analytics_data
from app.core.deps import get_current_user

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("")
def analytics(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return get_analytics_data(db, current_user.id)
