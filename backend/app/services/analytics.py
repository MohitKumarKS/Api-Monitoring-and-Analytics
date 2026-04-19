from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from datetime import datetime, timedelta
from app.models.log import Log
from app.models.api import API
from app.models.alert import Alert


def get_dashboard_summary(db: Session, user_id: int) -> dict:
    user_api_ids = [a.id for a in db.query(API.id).filter(API.created_by == user_id).all()]

    if not user_api_ids:
        return {
            "total_requests": 0,
            "error_rate": 0.0,
            "avg_response_time": 0,
            "active_apis": 0,
            "threat_level": "LOW",
            "avg_risk_score": 0.0,
            "sparklines": {"total_requests": [], "error_rate": [], "response_time": [], "active_apis": []},
            "traffic_chart": [],
            "status_distribution": [],
            "top_endpoints": [],
            "top_risky_ips": [],
        }

    total = db.query(func.count(Log.id)).filter(Log.api_id.in_(user_api_ids)).scalar() or 0
    errors = db.query(func.count(Log.id)).filter(
        Log.api_id.in_(user_api_ids), Log.status_code >= 400
    ).scalar() or 0
    error_rate = round((errors / total * 100), 2) if total > 0 else 0.0
    avg_rt = db.query(func.avg(Log.response_time)).filter(Log.api_id.in_(user_api_ids)).scalar() or 0
    active_apis = len(user_api_ids)

    # Threat level — based on avg risk score of last 100 logs + recent active alerts
    avg_risk_raw = (
        db.query(func.avg(Log.risk_score))
        .filter(Log.api_id.in_(user_api_ids))
        .scalar() or 0.0
    )
    avg_risk = round(float(avg_risk_raw), 1)

    recent_critical = (
        db.query(func.count(Alert.id))
        .filter(Alert.severity == "critical", Alert.status == "active",
                Alert.created_at >= datetime.utcnow() - timedelta(hours=1))
        .scalar() or 0
    )

    if avg_risk >= 50 or recent_critical >= 3:
        threat_level = "HIGH"
    elif avg_risk >= 20 or recent_critical >= 1:
        threat_level = "MEDIUM"
    else:
        threat_level = "LOW"

    # Sparkline data (last 8 days)
    sparklines = {"total_requests": [], "error_rate": [], "response_time": [], "active_apis": []}
    for i in range(7, -1, -1):
        day_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=i)
        day_end = day_start + timedelta(days=1)
        day_total = db.query(func.count(Log.id)).filter(
            Log.api_id.in_(user_api_ids), Log.timestamp >= day_start, Log.timestamp < day_end
        ).scalar() or 0
        day_errors = db.query(func.count(Log.id)).filter(
            Log.api_id.in_(user_api_ids), Log.timestamp >= day_start, Log.timestamp < day_end,
            Log.status_code >= 400
        ).scalar() or 0
        day_rt = db.query(func.avg(Log.response_time)).filter(
            Log.api_id.in_(user_api_ids), Log.timestamp >= day_start, Log.timestamp < day_end
        ).scalar() or 0
        sparklines["total_requests"].append(day_total)
        sparklines["error_rate"].append(round((day_errors / day_total * 100), 1) if day_total > 0 else 0)
        sparklines["response_time"].append(round(day_rt))
        sparklines["active_apis"].append(active_apis)

    # Traffic chart (last 6 hours, hourly)
    traffic_chart = []
    for i in range(5, -1, -1):
        hour_start = datetime.utcnow().replace(minute=0, second=0, microsecond=0) - timedelta(hours=i)
        hour_end = hour_start + timedelta(hours=1)
        count = db.query(func.count(Log.id)).filter(
            Log.api_id.in_(user_api_ids), Log.timestamp >= hour_start, Log.timestamp < hour_end
        ).scalar() or 0
        traffic_chart.append({"time": hour_start.strftime("%H:%M"), "requests": count})

    # Status distribution
    ok_count = db.query(func.count(Log.id)).filter(
        Log.api_id.in_(user_api_ids), Log.status_code >= 200, Log.status_code < 300
    ).scalar() or 0
    client_err = db.query(func.count(Log.id)).filter(
        Log.api_id.in_(user_api_ids), Log.status_code >= 400, Log.status_code < 500
    ).scalar() or 0
    server_err = db.query(func.count(Log.id)).filter(
        Log.api_id.in_(user_api_ids), Log.status_code >= 500
    ).scalar() or 0
    status_distribution = [
        {"name": "200 OK", "value": ok_count, "color": "#22C55E"},
        {"name": "400 Errors", "value": client_err, "color": "#F59E0B"},
        {"name": "500 Errors", "value": server_err, "color": "#EF4444"},
    ]

    # Top endpoints
    top_eps = (
        db.query(Log.endpoint, func.count(Log.id).label("requests"))
        .filter(Log.api_id.in_(user_api_ids))
        .group_by(Log.endpoint)
        .order_by(desc("requests"))
        .limit(4)
        .all()
    )
    top_endpoints = [{"endpoint": ep, "requests": cnt} for ep, cnt in top_eps]

    # Top risky IPs
    risky_rows = (
        db.query(
            Log.ip_address,
            func.count(Log.id).label("requests"),
            func.avg(Log.risk_score).label("avg_risk"),
        )
        .filter(Log.api_id.in_(user_api_ids))
        .group_by(Log.ip_address)
        .order_by(desc("avg_risk"))
        .limit(5)
        .all()
    )
    top_risky_ips = [
        {"ip": row.ip_address, "requests": row.requests, "risk": round(float(row.avg_risk), 1)}
        for row in risky_rows
    ]

    return {
        "total_requests": total,
        "error_rate": error_rate,
        "avg_response_time": round(avg_rt),
        "active_apis": active_apis,
        "threat_level": threat_level,
        "avg_risk_score": avg_risk,
        "sparklines": sparklines,
        "traffic_chart": traffic_chart,
        "status_distribution": status_distribution,
        "top_endpoints": top_endpoints,
        "top_risky_ips": top_risky_ips,
    }


def get_analytics_data(db: Session, user_id: int) -> dict:
    user_api_ids = [a.id for a in db.query(API.id).filter(API.created_by == user_id).all()]

    if not user_api_ids:
        return {
            "requests_per_minute": [],
            "error_rate_trend": [],
            "response_time_distribution": [],
            "top_apis": [],
            "summary": {"avg_rpm": 0, "total_calls": 0, "success_rate": 0.0, "active_alerts": 0},
        }

    # Requests per minute (last 10 minutes)
    rpm_data = []
    for i in range(9, -1, -1):
        min_start = datetime.utcnow().replace(second=0, microsecond=0) - timedelta(minutes=i)
        min_end = min_start + timedelta(minutes=1)
        count = db.query(func.count(Log.id)).filter(
            Log.api_id.in_(user_api_ids), Log.timestamp >= min_start, Log.timestamp < min_end
        ).scalar() or 0
        rpm_data.append({"time": min_start.strftime("%H:%M"), "requests": count})

    # Error rate trend (last 8 days)
    error_trend = []
    for i in range(7, -1, -1):
        day_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=i)
        day_end = day_start + timedelta(days=1)
        day_total = db.query(func.count(Log.id)).filter(
            Log.api_id.in_(user_api_ids), Log.timestamp >= day_start, Log.timestamp < day_end
        ).scalar() or 0
        day_errors = db.query(func.count(Log.id)).filter(
            Log.api_id.in_(user_api_ids), Log.timestamp >= day_start, Log.timestamp < day_end,
            Log.status_code >= 400
        ).scalar() or 0
        rate = round((day_errors / day_total * 100), 1) if day_total > 0 else 0.0
        error_trend.append({"date": day_start.strftime("%b %d"), "rate": rate})

    # Response time distribution
    buckets = [
        ("0-50ms", 0, 50),
        ("50-100ms", 50, 100),
        ("100-200ms", 100, 200),
        ("200-500ms", 200, 500),
        ("500ms+", 500, 999999),
    ]
    rt_dist = []
    for label, low, high in buckets:
        count = db.query(func.count(Log.id)).filter(
            Log.api_id.in_(user_api_ids),
            Log.response_time >= low,
            Log.response_time < high,
        ).scalar() or 0
        rt_dist.append({"range": label, "count": count})

    # Top APIs performance
    apis = db.query(API).filter(API.id.in_(user_api_ids)).all()
    top_apis = []
    for api in apis:
        api_total = db.query(func.count(Log.id)).filter(Log.api_id == api.id).scalar() or 0
        api_errors = db.query(func.count(Log.id)).filter(
            Log.api_id == api.id, Log.status_code >= 400
        ).scalar() or 0
        api_rt = db.query(func.avg(Log.response_time)).filter(Log.api_id == api.id).scalar() or 0
        err_rate = round((api_errors / api_total * 100), 1) if api_total > 0 else 0.0
        top_apis.append({
            "name": api.name,
            "requests": api_total,
            "avgResponse": round(api_rt),
            "errorRate": err_rate,
        })
    top_apis.sort(key=lambda x: x["requests"], reverse=True)

    total_all = sum(a["requests"] for a in top_apis)
    total_errors_val = db.query(func.count(Log.id)).filter(
        Log.api_id.in_(user_api_ids), Log.status_code >= 400
    ).scalar() or 0
    success_rate = round(((total_all - total_errors_val) / total_all * 100), 1) if total_all > 0 else 0.0
    avg_rpm = round(sum(r["requests"] for r in rpm_data) / len(rpm_data)) if rpm_data else 0
    active_alerts = db.query(func.count(Alert.id)).filter(Alert.status == "active").scalar() or 0

    return {
        "requests_per_minute": rpm_data,
        "error_rate_trend": error_trend,
        "response_time_distribution": rt_dist,
        "top_apis": top_apis,
        "summary": {
            "avg_rpm": avg_rpm,
            "total_calls": total_all,
            "success_rate": success_rate,
            "active_alerts": active_alerts,
        },
    }
