from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models.alert import Alert
from app.models.user import User
from app.schemas.alert import AlertOut

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=dict)
def list_alerts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    base_query = db.query(Alert).filter(Alert.user_id == current_user.id)
    alerts = base_query.order_by(Alert.created_at.desc()).limit(50).all()

    critical = (
        db.query(func.count(Alert.id))
        .filter(
            Alert.user_id == current_user.id,
            Alert.severity == "critical",
            Alert.status == "active",
        )
        .scalar()
        or 0
    )
    warnings = (
        db.query(func.count(Alert.id))
        .filter(
            Alert.user_id == current_user.id,
            Alert.severity == "warning",
            Alert.status == "active",
        )
        .scalar()
        or 0
    )
    resolved = (
        db.query(func.count(Alert.id))
        .filter(
            Alert.user_id == current_user.id,
            Alert.status == "resolved",
        )
        .scalar()
        or 0
    )
    info = (
        db.query(func.count(Alert.id))
        .filter(
            Alert.user_id == current_user.id,
            Alert.severity == "info",
            Alert.status == "active",
        )
        .scalar()
        or 0
    )

    return {
        "alerts": [AlertOut.model_validate(a) for a in alerts],
        "stats": {
            "critical": critical,
            "warnings": warnings,
            "resolved": resolved,
            "info": info,
        },
    }


@router.patch("/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    alert = (
        db.query(Alert)
        .filter(Alert.id == alert_id, Alert.user_id == current_user.id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.status = "resolved"
    alert.severity = "resolved"
    alert.type = "success"
    db.commit()
    db.refresh(alert)
    return alert
