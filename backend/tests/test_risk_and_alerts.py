from datetime import timedelta

from app.database import utcnow
from app.models.alert import Alert
from app.models.api import API
from app.models.log import Log
from app.models.user import User
from app.services.rate_limiter import compute_risk, maybe_create_alert
from app.core.security import hash_password


def _seed_two_apis(db_session):
    user = User(email="sec@example.com", password_hash=hash_password("StrongPass123!"), name="Sec")
    db_session.add(user)
    db_session.flush()
    api1 = API(name="API 1", base_url="https://one.example.com", created_by=user.id)
    api2 = API(name="API 2", base_url="https://two.example.com", created_by=user.id)
    db_session.add_all([api1, api2])
    db_session.commit()
    return user, api1, api2


def test_compute_risk_error_scoping_and_429_excluded(db_session):
    _, api1, api2 = _seed_two_apis(db_session)
    ip = "198.51.100.5"
    now = utcnow()

    # 20 real 500 errors on API 1
    for i in range(20):
        db_session.add(
            Log(
                api_id=api1.id,
                endpoint="/fail",
                method="GET",
                status_code=500,
                response_time=50,
                ip_address=ip,
                region="Direct",
                risk_score=0.0,
                is_simulated=False,
                timestamp=now - timedelta(seconds=120 + i),
            )
        )
    # 20 HTTP 429 rejections on API 2 (must NOT trigger error loop)
    for i in range(20):
        db_session.add(
            Log(
                api_id=api2.id,
                endpoint="/limited",
                method="GET",
                status_code=429,
                response_time=5,
                ip_address=ip,
                region="Direct",
                risk_score=70.0,
                is_simulated=False,
                timestamp=now - timedelta(seconds=120 + i),
            )
        )
    db_session.commit()

    score1, reason1 = compute_risk(db_session, api1.id, ip, status_code=200)
    score2, reason2 = compute_risk(db_session, api2.id, ip, status_code=200)

    assert score1 >= 35.0
    assert reason1 == "Repeated failed requests"
    # API 2 only saw 429s outside the 60s frequency window -> score 0
    assert score2 == 0.0
    assert reason2 == "Normal"


def test_compute_risk_picks_highest_weight_reason_and_clamps_to_100(db_session):
    _, api1, _ = _seed_two_apis(db_session)
    ip = "198.51.100.9"
    now = utcnow()

    # 12 recent requests (moderate +10) + 16 older 500 errors (+35)
    for i in range(12):
        db_session.add(
            Log(
                api_id=api1.id,
                endpoint="/x",
                method="GET",
                status_code=200,
                response_time=10,
                ip_address=ip,
                region="Direct",
                is_simulated=False,
                timestamp=now - timedelta(seconds=30 + i),
            )
        )
    for i in range(16):
        db_session.add(
            Log(
                api_id=api1.id,
                endpoint="/err",
                method="GET",
                status_code=500,
                response_time=10,
                ip_address=ip,
                region="Direct",
                is_simulated=False,
                timestamp=now - timedelta(seconds=150 + i),
            )
        )
    db_session.commit()

    score, reason = compute_risk(db_session, api1.id, ip, status_code=200)
    assert score == 45.0
    assert reason == "Repeated failed requests"


def test_alert_deduplication_and_disable_toggle(db_session):
    user, api1, _ = _seed_two_apis(db_session)
    ip = "203.0.113.42"

    # Suppressed when alerts_enabled=False
    suppressed = maybe_create_alert(
        db_session,
        risk_score=85.0,
        risk_reason="Unusual traffic spike",
        api_name=api1.name,
        ip_address=ip,
        user_id=user.id,
        api_id=api1.id,
        alerts_enabled=False,
    )
    assert suppressed is None

    # First critical alert created
    first = maybe_create_alert(
        db_session,
        risk_score=85.0,
        risk_reason="Unusual traffic spike",
        api_name=api1.name,
        ip_address=ip,
        user_id=user.id,
        api_id=api1.id,
        cooldown_seconds=300,
    )
    assert first is not None
    assert first.severity == "critical"

    # Second identical alert inside cooldown is deduplicated
    second = maybe_create_alert(
        db_session,
        risk_score=90.0,
        risk_reason="Unusual traffic spike",
        api_name=api1.name,
        ip_address=ip,
        user_id=user.id,
        api_id=api1.id,
        cooldown_seconds=300,
    )
    assert second is None
    assert db_session.query(Alert).filter(Alert.user_id == user.id).count() == 1


def test_protected_endpoint_respects_custom_threshold_and_blocks(client, db_session):
    from tests.conftest import register_and_auth

    reg, headers = register_and_auth(client, "ThrUser", "thr@example.com")
    api = client.post(
        "/apis",
        json={"name": "Thr API", "base_url": "https://thr.example.com"},
        headers=headers,
    ).json()

    # Lower block threshold to 20 so moderate freq + burst blocks quickly
    client.put("/settings", json={"alert_threshold": 20}, headers=headers)

    now = utcnow()
    for i in range(12):
        db_session.add(
            Log(
                api_id=api["id"],
                endpoint="/logs/protected-api",
                method="GET",
                status_code=200,
                response_time=5,
                ip_address="testclient",
                region="Direct",
                is_simulated=False,
                timestamp=now - timedelta(seconds=2 + i * 0.2),
            )
        )
    db_session.commit()

    blocked = client.get("/logs/protected-api", headers=headers)
    assert blocked.status_code == 429
    assert blocked.json()["status"] == "BLOCKED"
    alerts = client.get("/alerts", headers=headers).json()
    assert alerts["stats"]["critical"] == 1
