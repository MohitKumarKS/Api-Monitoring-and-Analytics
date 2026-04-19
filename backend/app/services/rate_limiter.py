from datetime import datetime, timedelta
from typing import Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.log import Log
from app.models.alert import Alert


def compute_risk(db: Session, api_id: int, ip_address: str, status_code: int) -> Tuple[float, str]:
    """
    Compute risk_score (0-100) and a human-readable risk_reason.

    Signals evaluated (additive):
      - Request frequency in last 60s from this IP to this API
      - Recent error count from this IP (last 5 min)
      - Sudden spike: requests in last 10s vs baseline
    """
    now = datetime.utcnow()

    # --- Signal 1: request frequency last 60s ---
    freq_count = (
        db.query(func.count(Log.id))
        .filter(
            Log.api_id == api_id,
            Log.ip_address == ip_address,
            Log.timestamp >= now - timedelta(seconds=60),
        )
        .scalar() or 0
    )

    # --- Signal 2: recent error count last 5 min from this IP ---
    error_count = (
        db.query(func.count(Log.id))
        .filter(
            Log.ip_address == ip_address,
            Log.status_code >= 400,
            Log.timestamp >= now - timedelta(minutes=5),
        )
        .scalar() or 0
    )

    # --- Signal 3: spike — requests in last 10s vs last 60s baseline ---
    spike_count = (
        db.query(func.count(Log.id))
        .filter(
            Log.api_id == api_id,
            Log.ip_address == ip_address,
            Log.timestamp >= now - timedelta(seconds=10),
        )
        .scalar() or 0
    )

    score = 0.0
    reasons = []

    # Frequency scoring
    if freq_count > 100:
        score += 50
        reasons.append("Unusual traffic spike")
    elif freq_count > 50:
        score += 35
        reasons.append("High request frequency")
    elif freq_count > 20:
        score += 20
        reasons.append("Elevated request rate")
    elif freq_count > 10:
        score += 10
        reasons.append("Moderate request rate")

    # Error scoring
    if error_count > 15:
        score += 35
        reasons.append("Repeated failed requests")
    elif error_count > 5:
        score += 20
        reasons.append("Multiple failed requests")
    elif status_code >= 400:
        score += 5
        reasons.append("Failed request")

    # Spike scoring
    if spike_count > 20:
        score += 20
        reasons.append("Burst spike detected")
    elif spike_count > 10:
        score += 10

    score = min(100.0, round(score, 2))

    if not reasons:
        reason = "Normal"
    elif score >= 70:
        reason = reasons[0]  # most severe
    else:
        reason = reasons[0]

    return score, reason


def maybe_create_alert(db: Session, risk_score: float, risk_reason: str, api_name: str, ip_address: str):
    if risk_score >= 70:
        alert = Alert(
            type="error",
            title="Rate Limit Exceeded",
            message=(
                f"API '{api_name}' blocked traffic from IP {ip_address}. "
                f"Reason: {risk_reason}. Risk score: {risk_score:.0f}/100."
            ),
            severity="critical",
            status="active",
        )
        db.add(alert)
        db.commit()
    elif risk_score >= 30:
        alert = Alert(
            type="warning",
            title="Elevated Risk Detected",
            message=(
                f"API '{api_name}' flagged traffic from IP {ip_address}. "
                f"Reason: {risk_reason}. Risk score: {risk_score:.0f}/100."
            ),
            severity="warning",
            status="active",
        )
        db.add(alert)
        db.commit()
