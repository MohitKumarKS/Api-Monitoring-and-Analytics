from datetime import timedelta
from typing import Optional

from sqlalchemy import case, desc, func
from sqlalchemy.orm import Session

from app.database import utcnow
from app.models.alert import Alert
from app.models.api import API
from app.models.health_check import HealthCheck
from app.models.log import Log

TIME_RANGE_MAP: dict[str, timedelta] = {
    "1h": timedelta(hours=1),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
}


def _percent_change(current: float, previous: float) -> float | None:
    if previous == 0:
        return None if current == 0 else 100.0
    return round(((current - previous) / previous) * 100.0, 1)


def compute_percentiles(values: list[int | float]) -> dict[str, int]:
    """Compute nearest-rank p50, p95, p99 latencies in milliseconds."""
    if not values:
        return {"p50": 0, "p95": 0, "p99": 0}
    sorted_vals = sorted(float(v) for v in values)
    n = len(sorted_vals)

    def pick(p: float) -> int:
        # Linear interpolation (matches PostgreSQL percentile_cont semantics)
        pos = (p / 100.0) * (n - 1)
        lo = int(pos)
        hi = min(lo + 1, n - 1)
        frac = pos - lo
        return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac)

    return {"p50": pick(50), "p95": pick(95), "p99": pick(99)}


def _resolve_user_api_ids(db: Session, user_id: int, api_id: Optional[int]) -> list[int]:
    user_api_ids = [
        a.id for a in db.query(API.id).filter(API.created_by == user_id).all()
    ]
    if api_id is not None:
        return [api_id] if api_id in user_api_ids else []
    return user_api_ids


def _base_log_filters(
    api_ids: list[int],
    include_simulated: bool,
    since=None,
) -> list:
    filters = [Log.api_id.in_(api_ids)]
    if not include_simulated:
        filters.append(Log.is_simulated.is_(False))
    if since is not None:
        filters.append(Log.timestamp >= since)
    return filters


def get_dashboard_summary(
    db: Session,
    user_id: int,
    include_simulated: bool = True,
    api_id: Optional[int] = None,
) -> dict:
    user_api_ids = _resolve_user_api_ids(db, user_id, api_id)
    active_alerts = (
        db.query(func.count(Alert.id))
        .filter(Alert.user_id == user_id, Alert.status == "active")
        .scalar()
        or 0
    )

    if not user_api_ids:
        return {
            "total_requests": 0,
            "error_rate": 0.0,
            "avg_response_time": 0,
            "active_apis": 0,
            "active_alerts": active_alerts,
            "threat_level": "LOW",
            "avg_risk_score": 0.0,
            "latency_percentiles": {"p50": 0, "p95": 0, "p99": 0},
            "data_breakdown": {"live_count": 0, "simulated_count": 0},
            "changes": {
                "total_requests": None,
                "error_rate": None,
                "avg_response_time": None,
            },
            "sparklines": {
                "total_requests": [],
                "error_rate": [],
                "response_time": [],
                "active_apis": [],
            },
            "traffic_chart": [],
            "status_distribution": [],
            "top_endpoints": [],
            "top_risky_ips": [],
        }

    now = utcnow()
    base_filters = _base_log_filters(user_api_ids, include_simulated)

    # Single consolidated aggregate query for totals, errors, avg latency, status buckets
    agg = (
        db.query(
            func.count(Log.id).label("total"),
            func.coalesce(func.sum(case((Log.status_code >= 400, 1), else_=0)), 0).label("errors"),
            func.coalesce(func.avg(Log.response_time), 0).label("avg_rt"),
            func.coalesce(
                func.sum(case(((Log.status_code >= 200) & (Log.status_code < 300), 1), else_=0)), 0
            ).label("ok_count"),
            func.coalesce(
                func.sum(case(((Log.status_code >= 300) & (Log.status_code < 400), 1), else_=0)), 0
            ).label("redirect_count"),
            func.coalesce(
                func.sum(case(((Log.status_code >= 400) & (Log.status_code < 500), 1), else_=0)), 0
            ).label("client_err"),
            func.coalesce(func.sum(case((Log.status_code >= 500, 1), else_=0)), 0).label("server_err"),
        )
        .filter(*base_filters)
        .one()
    )

    total = int(agg.total or 0)
    errors = int(agg.errors or 0)
    error_rate = round((errors / total * 100), 2) if total > 0 else 0.0
    avg_rt = float(agg.avg_rt or 0)
    active_apis = len(user_api_ids)

    # Live vs simulated breakdown across all owned APIs (unfiltered by include_simulated)
    bk = (
        db.query(
            func.coalesce(func.sum(case((Log.is_simulated.is_(False), 1), else_=0)), 0).label("live"),
            func.coalesce(func.sum(case((Log.is_simulated.is_(True), 1), else_=0)), 0).label("sim"),
        )
        .filter(Log.api_id.in_(user_api_ids))
        .one()
    )

    # Real 24h vs previous 24h delta comparisons (2 queries instead of 6)
    last_24h_start = now - timedelta(hours=24)
    prev_24h_start = now - timedelta(hours=48)

    curr_agg = (
        db.query(
            func.count(Log.id),
            func.coalesce(func.sum(case((Log.status_code >= 400, 1), else_=0)), 0),
            func.coalesce(func.avg(Log.response_time), 0),
        )
        .filter(*base_filters, Log.timestamp >= last_24h_start)
        .one()
    )
    prev_agg = (
        db.query(
            func.count(Log.id),
            func.coalesce(func.sum(case((Log.status_code >= 400, 1), else_=0)), 0),
            func.coalesce(func.avg(Log.response_time), 0),
        )
        .filter(
            *base_filters,
            Log.timestamp >= prev_24h_start,
            Log.timestamp < last_24h_start,
        )
        .one()
    )
    curr_total, curr_errors, curr_rt = int(curr_agg[0] or 0), int(curr_agg[1] or 0), float(curr_agg[2] or 0)
    prev_total, prev_errors, prev_rt = int(prev_agg[0] or 0), int(prev_agg[1] or 0), float(prev_agg[2] or 0)
    curr_err_rate = (curr_errors / curr_total * 100) if curr_total > 0 else 0.0
    prev_err_rate = (prev_errors / prev_total * 100) if prev_total > 0 else 0.0

    # Latency percentiles (recent 2000 rows keeps memory bounded)
    rt_samples = [
        row[0]
        for row in (
            db.query(Log.response_time)
            .filter(*base_filters)
            .order_by(desc(Log.timestamp))
            .limit(2000)
            .all()
        )
    ]
    latency_percentiles = compute_percentiles(rt_samples)

    # Threat level based on last 100 logs + tenant-scoped recent critical alerts
    last_100_scores = [
        row[0]
        for row in (
            db.query(Log.risk_score)
            .filter(*base_filters)
            .order_by(desc(Log.timestamp))
            .limit(100)
            .all()
        )
    ]
    avg_risk = (
        round(sum(float(s) for s in last_100_scores) / len(last_100_scores), 1)
        if last_100_scores
        else 0.0
    )

    recent_critical = (
        db.query(func.count(Alert.id))
        .filter(
            Alert.user_id == user_id,
            Alert.severity == "critical",
            Alert.status == "active",
            Alert.created_at >= now - timedelta(hours=1),
        )
        .scalar()
        or 0
    )

    if avg_risk >= 50 or recent_critical >= 3:
        threat_level = "HIGH"
    elif avg_risk >= 20 or recent_critical >= 1:
        threat_level = "MEDIUM"
    else:
        threat_level = "LOW"

    # Sparkline data (last 8 days, single query per day instead of 3)
    sparklines = {
        "total_requests": [],
        "error_rate": [],
        "response_time": [],
        "active_apis": [],
    }
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    for i in range(7, -1, -1):
        day_start = today_start - timedelta(days=i)
        day_end = day_start + timedelta(days=1)
        d = (
            db.query(
                func.count(Log.id),
                func.coalesce(func.sum(case((Log.status_code >= 400, 1), else_=0)), 0),
                func.coalesce(func.avg(Log.response_time), 0),
            )
            .filter(*base_filters, Log.timestamp >= day_start, Log.timestamp < day_end)
            .one()
        )
        dt, de, dr = int(d[0] or 0), int(d[1] or 0), float(d[2] or 0)
        sparklines["total_requests"].append(dt)
        sparklines["error_rate"].append(round((de / dt * 100), 1) if dt > 0 else 0.0)
        sparklines["response_time"].append(round(dr))
        sparklines["active_apis"].append(active_apis)

    # Traffic chart (last 6 hours, hourly)
    traffic_chart = []
    this_hour = now.replace(minute=0, second=0, microsecond=0)
    for i in range(5, -1, -1):
        hour_start = this_hour - timedelta(hours=i)
        hour_end = hour_start + timedelta(hours=1)
        count = (
            db.query(func.count(Log.id))
            .filter(*base_filters, Log.timestamp >= hour_start, Log.timestamp < hour_end)
            .scalar()
            or 0
        )
        traffic_chart.append({"time": hour_start.strftime("%H:%M"), "requests": count})

    status_distribution = [
        {"name": "2xx OK", "value": int(agg.ok_count or 0), "color": "#22C55E"},
        {"name": "3xx Redirect", "value": int(agg.redirect_count or 0), "color": "#3B82F6"},
        {"name": "4xx Client Err", "value": int(agg.client_err or 0), "color": "#F59E0B"},
        {"name": "5xx Server Err", "value": int(agg.server_err or 0), "color": "#EF4444"},
    ]
    status_distribution = [s for s in status_distribution if s["value"] > 0] or status_distribution[:3]

    top_eps = (
        db.query(Log.endpoint, func.count(Log.id).label("requests"))
        .filter(*base_filters)
        .group_by(Log.endpoint)
        .order_by(desc("requests"))
        .limit(5)
        .all()
    )
    top_endpoints = [{"endpoint": ep, "requests": cnt} for ep, cnt in top_eps]

    risky_rows = (
        db.query(
            Log.ip_address,
            func.count(Log.id).label("requests"),
            func.avg(Log.risk_score).label("avg_risk"),
        )
        .filter(*base_filters)
        .group_by(Log.ip_address)
        .order_by(desc("avg_risk"))
        .limit(5)
        .all()
    )
    top_risky_ips = [
        {
            "ip": row.ip_address,
            "requests": row.requests,
            "risk": round(float(row.avg_risk), 1),
        }
        for row in risky_rows
    ]

    return {
        "total_requests": total,
        "error_rate": error_rate,
        "avg_response_time": round(avg_rt),
        "active_apis": active_apis,
        "active_alerts": active_alerts,
        "threat_level": threat_level,
        "avg_risk_score": avg_risk,
        "latency_percentiles": latency_percentiles,
        "data_breakdown": {
            "live_count": int(bk.live or 0),
            "simulated_count": int(bk.sim or 0),
        },
        "changes": {
            "total_requests": _percent_change(curr_total, prev_total),
            "error_rate": _percent_change(curr_err_rate, prev_err_rate),
            "avg_response_time": _percent_change(curr_rt, prev_rt),
        },
        "sparklines": sparklines,
        "traffic_chart": traffic_chart,
        "status_distribution": status_distribution,
        "top_endpoints": top_endpoints,
        "top_risky_ips": top_risky_ips,
    }


def get_analytics_data(
    db: Session,
    user_id: int,
    time_range: str = "7d",
    include_simulated: bool = True,
    api_id: Optional[int] = None,
) -> dict:
    delta = TIME_RANGE_MAP.get(time_range, TIME_RANGE_MAP["7d"])
    resolved_range = time_range if time_range in TIME_RANGE_MAP else "7d"
    user_api_ids = _resolve_user_api_ids(db, user_id, api_id)
    active_alerts = (
        db.query(func.count(Alert.id))
        .filter(Alert.user_id == user_id, Alert.status == "active")
        .scalar()
        or 0
    )

    if not user_api_ids:
        return {
            "requests_per_minute": [],
            "error_rate_trend": [],
            "response_time_distribution": [],
            "top_apis": [],
            "latency_percentiles": {"p50": 0, "p95": 0, "p99": 0},
            "data_breakdown": {"live_count": 0, "simulated_count": 0},
            "filters": {
                "time_range": resolved_range,
                "include_simulated": include_simulated,
                "api_id": api_id,
            },
            "summary": {
                "avg_rpm": 0,
                "total_calls": 0,
                "success_rate": 0.0,
                "active_alerts": active_alerts,
            },
        }

    now = utcnow()
    since = now - delta
    base_filters = _base_log_filters(user_api_ids, include_simulated, since=since)

    # Breakdown inside selected time range
    bk = (
        db.query(
            func.coalesce(func.sum(case((Log.is_simulated.is_(False), 1), else_=0)), 0).label("live"),
            func.coalesce(func.sum(case((Log.is_simulated.is_(True), 1), else_=0)), 0).label("sim"),
        )
        .filter(Log.api_id.in_(user_api_ids), Log.timestamp >= since)
        .one()
    )

    # Requests per minute (last 10 minutes within filters)
    rpm_data = []
    this_min = now.replace(second=0, microsecond=0)
    for i in range(9, -1, -1):
        min_start = this_min - timedelta(minutes=i)
        min_end = min_start + timedelta(minutes=1)
        count = (
            db.query(func.count(Log.id))
            .filter(*base_filters, Log.timestamp >= min_start, Log.timestamp < min_end)
            .scalar()
            or 0
        )
        rpm_data.append({"time": min_start.strftime("%H:%M"), "requests": count})

    # Error rate trend buckets matched to selected time_range
    if resolved_range == "1h":
        bucket_count, bucket_step, fmt = 6, timedelta(minutes=10), "%H:%M"
        anchor = now.replace(second=0, microsecond=0)
    elif resolved_range == "24h":
        bucket_count, bucket_step, fmt = 8, timedelta(hours=3), "%H:%M"
        anchor = now.replace(minute=0, second=0, microsecond=0)
    else:
        bucket_count = 8 if resolved_range == "7d" else 10
        bucket_step = timedelta(days=1) if resolved_range == "7d" else timedelta(days=3)
        fmt = "%b %d"
        anchor = now.replace(hour=0, minute=0, second=0, microsecond=0)

    error_trend = []
    for i in range(bucket_count - 1, -1, -1):
        b_start = anchor - bucket_step * i
        b_end = b_start + bucket_step
        row = (
            db.query(
                func.count(Log.id),
                func.coalesce(func.sum(case((Log.status_code >= 400, 1), else_=0)), 0),
            )
            .filter(*base_filters, Log.timestamp >= b_start, Log.timestamp < b_end)
            .one()
        )
        bt, be = int(row[0] or 0), int(row[1] or 0)
        error_trend.append({
            "date": b_start.strftime(fmt),
            "rate": round((be / bt * 100), 1) if bt > 0 else 0.0,
        })

    # Single query for response time distribution buckets
    rt_row = (
        db.query(
            func.coalesce(func.sum(case((Log.response_time < 50, 1), else_=0)), 0),
            func.coalesce(func.sum(case(((Log.response_time >= 50) & (Log.response_time < 100), 1), else_=0)), 0),
            func.coalesce(func.sum(case(((Log.response_time >= 100) & (Log.response_time < 200), 1), else_=0)), 0),
            func.coalesce(func.sum(case(((Log.response_time >= 200) & (Log.response_time < 500), 1), else_=0)), 0),
            func.coalesce(func.sum(case((Log.response_time >= 500, 1), else_=0)), 0),
        )
        .filter(*base_filters)
        .one()
    )
    rt_dist = [
        {"range": "0-50ms", "count": int(rt_row[0] or 0)},
        {"range": "50-100ms", "count": int(rt_row[1] or 0)},
        {"range": "100-200ms", "count": int(rt_row[2] or 0)},
        {"range": "200-500ms", "count": int(rt_row[3] or 0)},
        {"range": "500ms+", "count": int(rt_row[4] or 0)},
    ]

    # Percentiles inside selected time window
    rt_values = [
        r[0]
        for r in (
            db.query(Log.response_time)
            .filter(*base_filters)
            .order_by(desc(Log.timestamp))
            .limit(5000)
            .all()
        )
    ]
    latency_percentiles = compute_percentiles(rt_values)

    # Consolidated per-API stats (1 query) + health-check availability (1 query)
    apis_by_id = {
        a.id: a for a in db.query(API).filter(API.id.in_(user_api_ids)).all()
    }
    api_log_stats = {
        row.api_id: row
        for row in (
            db.query(
                Log.api_id,
                func.count(Log.id).label("total"),
                func.coalesce(func.sum(case((Log.status_code >= 400, 1), else_=0)), 0).label("errors"),
                func.coalesce(func.avg(Log.response_time), 0).label("avg_rt"),
            )
            .filter(*base_filters)
            .group_by(Log.api_id)
            .all()
        )
    }
    hc_stats = {
        row.api_id: row
        for row in (
            db.query(
                HealthCheck.api_id,
                func.count(HealthCheck.id).label("total_checks"),
                func.coalesce(
                    func.sum(case((HealthCheck.is_healthy.is_(True), 1), else_=0)), 0
                ).label("healthy_checks"),
            )
            .filter(HealthCheck.api_id.in_(user_api_ids), HealthCheck.checked_at >= since)
            .group_by(HealthCheck.api_id)
            .all()
        )
    }

    top_apis = []
    total_all = 0
    total_errors_val = 0
    for aid, api in apis_by_id.items():
        st = api_log_stats.get(aid)
        api_total = int(st.total or 0) if st else 0
        api_errors = int(st.errors or 0) if st else 0
        api_rt = float(st.avg_rt or 0) if st else 0.0
        total_all += api_total
        total_errors_val += api_errors

        hc = hc_stats.get(aid)
        if hc and hc.total_checks > 0:
            availability = round((int(hc.healthy_checks) / int(hc.total_checks)) * 100.0, 1)
            probe_count = int(hc.total_checks)
        else:
            availability = None
            probe_count = 0

        top_apis.append({
            "api_id": aid,
            "name": api.name,
            "requests": api_total,
            "avgResponse": round(api_rt),
            "errorRate": round((api_errors / api_total * 100), 1) if api_total > 0 else 0.0,
            "availability": availability,
            "healthChecks": probe_count,
        })
    top_apis.sort(key=lambda x: x["requests"], reverse=True)

    success_rate = (
        round(((total_all - total_errors_val) / total_all * 100), 1)
        if total_all > 0
        else 0.0
    )
    avg_rpm = round(sum(r["requests"] for r in rpm_data) / len(rpm_data)) if rpm_data else 0

    return {
        "requests_per_minute": rpm_data,
        "error_rate_trend": error_trend,
        "response_time_distribution": rt_dist,
        "top_apis": top_apis,
        "latency_percentiles": latency_percentiles,
        "data_breakdown": {
            "live_count": int(bk.live or 0),
            "simulated_count": int(bk.sim or 0),
        },
        "filters": {
            "time_range": resolved_range,
            "include_simulated": include_simulated,
            "api_id": api_id,
        },
        "summary": {
            "avg_rpm": avg_rpm,
            "total_calls": total_all,
            "success_rate": success_rate,
            "active_alerts": active_alerts,
        },
    }
