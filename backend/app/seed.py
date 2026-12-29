"""
Seed script — run from inside the backend/ folder:

    cd backend
    python -m app.seed

Populates an explicitly labeled demo dataset (all seeded logs have is_simulated=True).
"""
import os
import random
import sys
from datetime import timedelta

_here = os.path.dirname(os.path.abspath(__file__))
_root = os.path.dirname(_here)
if _root not in sys.path:
    sys.path.insert(0, _root)

from app.core.security import generate_raw_api_key, hash_password
from app.database import Base, SessionLocal, engine, utcnow
from app.models.alert import Alert
from app.models.api import API
from app.models.log import Log
from app.models.settings import Settings
from app.models.user import User

REGIONS = ["US-East", "US-West", "EU-West", "AP-South", "AP-East"]
METHODS = ["GET", "GET", "GET", "POST", "POST", "PUT", "DELETE"]
ENDPOINTS = [
    "/api/users", "/api/users/123", "/api/users/search",
    "/api/orders", "/api/orders/789",
    "/api/products", "/api/products/456",
    "/api/auth/login", "/api/auth/refresh",
    "/api/payments", "/api/payments/confirm",
]
STATUS_CODES = [200, 200, 200, 200, 201, 201, 204, 400, 401, 404, 500]
IPS = [f"192.168.1.{i}" for i in range(1, 21)]


def risk_reason_for(score: float, status: int) -> str:
    if score >= 70:
        return random.choice(["Simulated traffic spike", "Simulated repeated failures"])
    if score >= 30:
        return random.choice(["Simulated high frequency", "Simulated elevated rate"])
    if status >= 400:
        return "Simulated failed request"
    return "Simulated normal traffic"


def seed():
    Base.metadata.create_all(bind=engine)
    print("[OK] Tables verified / created.")

    db = SessionLocal()
    try:
        demo_email = "demo@apimonitor.com"
        if db.query(User).filter(User.email == demo_email).first():
            print("[INFO] Database already seeded. Skipping.")
            return

        demo_password = os.getenv("DEMO_USER_PASSWORD", "demo1234")
        _, key_prefix, key_hash = generate_raw_api_key()
        user = User(
            email=demo_email,
            password_hash=hash_password(demo_password),
            name="Demo User",
            api_key_hash=key_hash,
            api_key_prefix=key_prefix,
        )
        db.add(user)
        db.flush()

        db.add(
            Settings(
                user_id=user.id,
                email_notifications=True,
                slack_notifications=False,
                alerts_enabled=True,
                two_factor_auth=False,
                alert_threshold=70.0,
            )
        )

        api_data = [
            ("User Service API", "https://api.example.com/users", "Handles user management and profiles"),
            ("Payment Gateway", "https://api.example.com/payments", "Processes payments and transactions"),
            ("Product Catalog", "https://api.example.com/products", "Manages product listings and inventory"),
            ("Order Management", "https://api.example.com/orders", "Tracks and manages customer orders"),
            ("Authentication Service", "https://api.example.com/auth", "Handles login, tokens, and sessions"),
        ]
        now = utcnow()
        apis = []
        for name, url, desc in api_data:
            api = API(
                name=name,
                base_url=url,
                description=desc,
                created_by=user.id,
                created_at=now - timedelta(days=random.randint(10, 60)),
            )
            db.add(api)
            apis.append(api)
        db.flush()

        logs = []
        for _ in range(500):
            api = random.choice(apis)
            status_code = random.choice(STATUS_CODES)
            risk = round(random.uniform(0, 28), 2)
            logs.append(
                Log(
                    api_id=api.id,
                    endpoint=random.choice(ENDPOINTS),
                    method=random.choice(METHODS),
                    status_code=status_code,
                    response_time=random.randint(30, 1500),
                    ip_address=random.choice(IPS),
                    region=random.choice(REGIONS),
                    risk_score=risk,
                    risk_reason=risk_reason_for(risk, status_code),
                    is_simulated=True,
                    source="simulated",
                    timestamp=now - timedelta(
                        days=random.randint(0, 7),
                        hours=random.randint(0, 23),
                        minutes=random.randint(0, 59),
                    ),
                )
            )

        for _ in range(30):
            api = random.choice(apis)
            status_code = random.choice([400, 401, 403, 404])
            risk = round(random.uniform(30, 69), 2)
            logs.append(
                Log(
                    api_id=api.id,
                    endpoint=random.choice(["/api/auth/login", "/api/users", "/api/payments"]),
                    method=random.choice(["POST", "GET"]),
                    status_code=status_code,
                    response_time=random.randint(40, 200),
                    ip_address=f"172.16.{random.randint(0, 5)}.{random.randint(1, 50)}",
                    region=random.choice(REGIONS),
                    risk_score=risk,
                    risk_reason=risk_reason_for(risk, status_code),
                    is_simulated=True,
                    source="simulated",
                    timestamp=now - timedelta(
                        hours=random.randint(0, 48),
                        minutes=random.randint(0, 59),
                    ),
                )
            )

        for _ in range(15):
            api = random.choice(apis)
            risk = round(random.uniform(72, 97), 2)
            logs.append(
                Log(
                    api_id=api.id,
                    endpoint="/api/auth/login",
                    method="POST",
                    status_code=401,
                    response_time=random.randint(40, 80),
                    ip_address="10.0.0.99",
                    region="US-East",
                    risk_score=risk,
                    risk_reason=risk_reason_for(risk, 401),
                    is_simulated=True,
                    source="simulated",
                    timestamp=now - timedelta(minutes=random.randint(1, 60)),
                )
            )

        db.add_all(logs)

        alert_rows = [
            ("error", "High Error Rate Detected",
             "[DEMO] Payment Gateway API error rate exceeded 5% threshold",
             "critical", "active", apis[1].id, None),
            ("warning", "Slow Response Time",
             "[DEMO] User Service API response time increased to 450ms",
             "warning", "active", apis[0].id, None),
            ("success", "Issue Resolved",
             "[DEMO] Database connection pool has been restored to normal",
             "resolved", "resolved", None, None),
            ("info", "Maintenance Scheduled",
             "[DEMO] System maintenance scheduled for next Sunday at 2:00 AM UTC",
             "info", "active", None, None),
            ("error", "Rate Limit Exceeded",
             "[DEMO] Auth Service flagged traffic from IP 10.0.0.99 (risk 88/100).",
             "critical", "active", apis[4].id, "10.0.0.99"),
            ("warning", "Elevated Risk Detected",
             "[DEMO] Product Catalog flagged traffic from IP 172.16.0.12 (risk 45/100).",
             "warning", "active", apis[2].id, "172.16.0.12"),
            ("success", "Deployment Successful",
             "[DEMO] Demo dataset initialized successfully",
             "resolved", "resolved", None, None),
        ]
        for i, (atype, title, msg, severity, astatus, api_id, ip_addr) in enumerate(alert_rows):
            db.add(
                Alert(
                    user_id=user.id,
                    api_id=api_id,
                    ip_address=ip_addr,
                    type=atype,
                    title=title,
                    message=msg,
                    severity=severity,
                    status=astatus,
                    created_at=now - timedelta(hours=i * 2 + 1),
                )
            )

        db.commit()
        print("[OK] Demo database seeded successfully!")
        print(f"   Demo email : {demo_email}")
    except Exception as exc:
        db.rollback()
        print(f"[ERROR] Seed failed: {exc}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
