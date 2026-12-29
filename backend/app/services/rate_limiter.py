from datetime import timedelta
from typing import Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import config
from app.database import utcnow
from app.models.alert import Alert
from app.models.log import Log


def compute_risk(
    db: Session,
    api_id: int,
    ip_address: str,
    status_code: int,
    freq_window_seconds: Optional[int] = None,
    error_window_seconds: Optional[int] = None,
    spike_window_seconds: Optional[int] = None,
) -> Tuple[float, str]:
    """
    Compute deterministic IP risk_score (0-100) and the highest-impact risk_reason.

    Signals evaluated (additive, clamped to [0, 100]):
      1. Request frequency from this IP to this API within freq_window (default 60s).
      2. Recent non-429 error count (status >= 400 and != 429) from this IP to THIS API
         within error_window (default 300s) — avoids cross-tenant bleed and prevents
         429 rate-limit rejections from creating an infinite self-feeding error loop.
      3. Burst spike: requests/sec in spike_window (default 10s) compared against the
         baseline requests/sec across freq_window (with minimum count guard).
    """
    now = utcnow()
    freq_win = freq_window_seconds or config.DEFAULT_FREQ_WINDOW_SECONDS
    err_win = error_window_seconds or config.DEFAULT_ERROR_WINDOW_SECONDS
    spike_win = spike_window_seconds or config.DEFAULT_SPIKE_WINDOW_SECONDS

    # --- Signal 1: request frequency in freq_window (API + IP scoped) ---
    freq_count = (
        db.query(func.count(Log.id))
        .filter(
            Log.api_id == api_id,
            Log.ip_address == ip_address,
            Log.timestamp >= now - timedelta(seconds=freq_win),
            Log.is_simulated.is_(False),
        )
        .scalar()
        or 0
    )

    # --- Signal 2: error count in error_window (API + IP scoped, excludes 429 loop) ---
    error_count = (
        db.query(func.count(Log.id))
        .filter(
            Log.api_id == api_id,
            Log.ip_address == ip_address,
            Log.status_code >= 400,
            Log.status_code != 429,
            Log.timestamp >= now - timedelta(seconds=err_win),
            Log.is_simulated.is_(False),
        )
        .scalar()
        or 0
    )

    # --- Signal 3: burst rate in spike_window vs baseline rate in freq_window ---
    spike_count = (
        db.query(func.count(Log.id))
        .filter(
            Log.api_id == api_id,
            Log.ip_address == ip_address,
            Log.timestamp >= now - timedelta(seconds=spike_win),
            Log.is_simulated.is_(False),
        )
        .scalar()
        or 0
    )

    scored_reasons: list[tuple[float, str]] = []

    # Frequency scoring
    if freq_count > 100:
        scored_reasons.append((50.0, "Unusual traffic spike"))
    elif freq_count > 50:
        scored_reasons.append((35.0, "High request frequency"))
    elif freq_count > 20:
        scored_reasons.append((20.0, "Elevated request rate"))
    elif freq_count > 10:
        scored_reasons.append((10.0, "Moderate request rate"))

    # Error scoring (excludes 429 feedback loop)
    if error_count > 15:
        scored_reasons.append((35.0, "Repeated failed requests"))
    elif error_count > 5:
        scored_reasons.append((20.0, "Multiple failed requests"))
    elif status_code >= 400 and status_code != 429:
        scored_reasons.append((5.0, "Failed request"))

    # Burst scoring: compare recent RPS vs baseline RPS
    recent_rps = spike_count / max(1, spike_win)
    baseline_rps = freq_count / max(1, freq_win)
    if spike_count > 20 or (spike_count >= 10 and baseline_rps > 0 and recent_rps >= baseline_rps * 3.0):
        scored_reasons.append((20.0, "Burst spike detected"))
    elif spike_count > 10 or (spike_count >= 5 and baseline_rps > 0 and recent_rps >= baseline_rps * 2.0):
        scored_reasons.append((10.0, "Short burst detected"))

    raw_score = sum(points for points, _ in scored_reasons)
    score = max(0.0, min(100.0, round(raw_score, 2)))

    if not scored_reasons:
        return score, "Normal"

    # Choose the reason with the highest individual contribution
    _, primary_reason = max(scored_reasons, key=lambda item: item[0])
    return score, primary_reason


def maybe_create_alert(
    db: Session,
    risk_score: float,
    risk_reason: str,
    api_name: str,
    ip_address: str,
    user_id: int,
    api_id: Optional[int] = None,
    warning_threshold: Optional[float] = None,
    block_threshold: Optional[float] = None,
    alerts_enabled: bool = True,
    cooldown_seconds: Optional[int] = None,
) -> Optional[Alert]:
    """
    Create a tenant-scoped alert if enabled and not duplicated within cooldown window.
    Returns the created Alert, or None if suppressed/deduplicated.
    """
    if not alerts_enabled:
        return None

    warn_thr = (
        config.RISK_WARNING_THRESHOLD
        if warning_threshold is None
        else warning_threshold
    )
    block_thr = (
        config.RISK_BLOCK_THRESHOLD if block_threshold is None else block_threshold
    )
    cooldown = (
        config.ALERT_COOLDOWN_SECONDS
        if cooldown_seconds is None
        else cooldown_seconds
    )

    if risk_score >= block_thr:
        severity = "critical"
        alert_type = "error"
        title = "Rate Limit Exceeded"
        action_verb = "blocked"
    elif risk_score >= warn_thr:
        severity = "warning"
        alert_type = "warning"
        title = "Elevated Risk Detected"
        action_verb = "flagged"
    else:
        return None

    # Deduplication: suppress identical active alerts within cooldown window
    if cooldown > 0:
        cutoff = utcnow() - timedelta(seconds=cooldown)
        existing = (
            db.query(Alert)
            .filter(
                Alert.user_id == user_id,
                Alert.api_id == api_id,
                Alert.ip_address == ip_address,
                Alert.severity == severity,
                Alert.status == "active",
                Alert.created_at >= cutoff,
            )
            .first()
        )
        if existing:
            return None

    alert = Alert(
        user_id=user_id,
        api_id=api_id,
        ip_address=ip_address,
        type=alert_type,
        title=title,
        message=(
            f"API '{api_name}' {action_verb} traffic from IP {ip_address}. "
            f"Reason: {risk_reason}. Risk score: {risk_score:.0f}/100."
        ),
        severity=severity,
        status="active",
        created_at=utcnow(),
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert
