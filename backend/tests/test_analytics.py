from datetime import timedelta

from app.database import utcnow
from app.models.health_check import HealthCheck
from app.models.log import Log
from app.services.analytics import compute_percentiles
from tests.conftest import register_and_auth


def test_compute_percentiles_accuracy():
    assert compute_percentiles([]) == {"p50": 0, "p95": 0, "p99": 0}
    vals = list(range(1, 101))  # 1..100ms
    p = compute_percentiles(vals)
    assert p["p50"] == 50 or p["p50"] == 51
    assert p["p95"] >= 95
    assert p["p99"] >= 99


def test_analytics_time_range_live_only_and_availability(client, db_session):
    _, headers_a = register_and_auth(client, "AnaA", "ana_a@example.com")
    _, headers_b = register_and_auth(client, "AnaB", "ana_b@example.com")

    api1 = client.post("/apis", json={"name": "Live API", "base_url": "https://live.example.com"}, headers=headers_a).json()
    api2 = client.post("/apis", json={"name": "Other API", "base_url": "https://other.example.com"}, headers=headers_a).json()

    now = utcnow()
    # 5 recent live logs on api1 (100, 200, 300, 400, 500ms; 1 error)
    for idx, rt in enumerate([100, 200, 300, 400, 500]):
        db_session.add(
            Log(
                api_id=api1["id"],
                endpoint="/live",
                method="GET",
                status_code=500 if idx == 4 else 200,
                response_time=rt,
                ip_address="203.0.113.1",
                region="Gateway",
                risk_score=5.0,
                is_simulated=False,
                source="gateway",
                timestamp=now - timedelta(minutes=idx + 1),
            )
        )
    # 1 older simulated log (2 days ago, huge latency 5000ms)
    db_session.add(
        Log(
            api_id=api1["id"],
            endpoint="/sim",
            method="GET",
            status_code=200,
            response_time=5000,
            ip_address="10.0.0.1",
            region="US-East",
            risk_score=50.0,
            is_simulated=True,
            source="simulated",
            timestamp=now - timedelta(days=2),
        )
    )
    # Health checks strictly separate: 3 healthy, 1 unhealthy -> 75.0% availability
    for ok in [True, True, True, False]:
        db_session.add(
            HealthCheck(
                api_id=api1["id"],
                status_code=200 if ok else 503,
                response_time_ms=25,
                is_healthy=ok,
                checked_at=now - timedelta(minutes=5),
            )
        )
    db_session.commit()

    # Live-only over 7d excludes the 5000ms simulated row
    live_7d = client.get("/analytics?time_range=7d&include_simulated=false", headers=headers_a).json()
    assert live_7d["summary"]["total_calls"] == 5
    assert live_7d["data_breakdown"] == {"live_count": 5, "simulated_count": 1}
    assert live_7d["latency_percentiles"]["p50"] == 300
    assert live_7d["latency_percentiles"]["p99"] <= 500

    api1_row = next(a for a in live_7d["top_apis"] if a["api_id"] == api1["id"])
    assert api1_row["availability"] == 75.0
    assert api1_row["healthChecks"] == 4
    api2_row = next(a for a in live_7d["top_apis"] if a["api_id"] == api2["id"])
    assert api2_row["availability"] is None

    # Including simulated over 7d includes all 6 rows
    all_7d = client.get("/analytics?time_range=7d&include_simulated=true", headers=headers_a).json()
    assert all_7d["summary"]["total_calls"] == 6
    assert all_7d["latency_percentiles"]["p99"] > 500

    # 1h excludes the 2-day-old simulated row even when include_simulated=true
    one_hour = client.get("/analytics?time_range=1h&include_simulated=true", headers=headers_a).json()
    assert one_hour["summary"]["total_calls"] == 5

    # Invalid time_range rejected (422)
    assert client.get("/analytics?time_range=99y", headers=headers_a).status_code == 422

    # Tenant isolation: User B filtering by User A's api_id sees nothing
    iso_b = client.get(f"/analytics?api_id={api1['id']}", headers=headers_b).json()
    assert iso_b["summary"]["total_calls"] == 0
    assert iso_b["top_apis"] == []

    # Dashboard live-only filter
    dash_live = client.get("/dashboard?include_simulated=false", headers=headers_a).json()
    assert dash_live["total_requests"] == 5
    assert dash_live["data_breakdown"] == {"live_count": 5, "simulated_count": 1}
    assert dash_live["latency_percentiles"]["p50"] == 300
