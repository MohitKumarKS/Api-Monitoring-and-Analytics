from app.models.alert import Alert
from app.models.log import Log
from tests.conftest import register_and_auth


def test_user_cannot_access_other_users_apis_logs_or_alerts(client, db_session):
    user_a, headers_a = register_and_auth(client, "User A", "a@example.com")
    user_b, headers_b = register_and_auth(client, "User B", "b@example.com")

    # User A registers an API and creates logs + alert
    api_resp = client.post(
        "/apis",
        json={"name": "A Service", "base_url": "https://a.example.com", "description": "private"},
        headers=headers_a,
    )
    assert api_resp.status_code == 201
    api_a_id = api_resp.json()["id"]

    db_session.add(
        Log(
            api_id=api_a_id,
            endpoint="/secret",
            method="GET",
            status_code=200,
            response_time=42,
            ip_address="203.0.113.10",
            region="US-East",
            risk_score=10.0,
            risk_reason="Normal",
            is_simulated=False,
        )
    )
    alert_a = Alert(
        user_id=user_a["user"]["id"],
        api_id=api_a_id,
        ip_address="203.0.113.10",
        type="error",
        title="Private Alert",
        message="Only A should see this",
        severity="critical",
        status="active",
    )
    db_session.add(alert_a)
    db_session.commit()
    db_session.refresh(alert_a)

    # User B API isolation
    assert client.get("/apis", headers=headers_b).json() == []
    assert client.put(f"/apis/{api_a_id}", json={"name": "Hacked"}, headers=headers_b).status_code == 404
    assert client.delete(f"/apis/{api_a_id}", headers=headers_b).status_code == 404

    # User B log & export isolation
    logs_b = client.get("/logs", headers=headers_b).json()
    assert logs_b["total"] == 0
    assert client.get(f"/logs?api_id={api_a_id}", headers=headers_b).json()["total"] == 0

    csv_b = client.get(f"/logs/export?api_id={api_a_id}", headers=headers_b)
    assert csv_b.status_code == 200
    assert "/secret" not in csv_b.text

    # User B alert isolation
    alerts_b = client.get("/alerts", headers=headers_b).json()
    assert alerts_b["alerts"] == []
    assert alerts_b["stats"]["critical"] == 0
    assert client.patch(f"/alerts/{alert_a.id}/resolve", headers=headers_b).status_code == 404

    # User B dashboard & analytics must not leak User A's alerts
    dash_b = client.get("/dashboard", headers=headers_b).json()
    assert dash_b["active_alerts"] == 0
    assert dash_b["total_requests"] == 0
    analytics_b = client.get("/analytics", headers=headers_b).json()
    assert analytics_b["summary"]["active_alerts"] == 0

    # User A still owns everything
    assert client.get("/alerts", headers=headers_a).json()["stats"]["critical"] == 1
    assert client.get("/logs", headers=headers_a).json()["total"] == 1
    assert user_b["user"]["id"] != user_a["user"]["id"]
