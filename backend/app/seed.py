"""
Seed script — run from inside the backend/ folder:

    cd backend
    python -m app.seed

Or directly:

    cd backend/app
    python seed.py
"""
import random
import secrets
import sys
import os
from datetime import datetime, timedelta

# Make sure the backend/ directory is on the path regardless of how this is invoked
_here = os.path.dirname(os.path.abspath(__file__))          # backend/app/
_root = os.path.dirname(_here)                               # backend/
if _root not in sys.path:
    sys.path.insert(0, _root)

from app.database import SessionLocal, engine, Base
from app.models.user import User
from app.models.api import API
from app.models.log import Log
from app.models.alert import Alert
from app.models.settings import Settings
from app.core.security import hash_password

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
IPS = [f"192.168.{random.randint(1, 5)}.{i}" for i in range(1, 21)]


def risk_reason_for(score: float, status: int) -> str:
    if score >= 70:
        return random.choice(["Unusual traffic spike", "Repeated failed requests", "Burst spike detected"])
    elif score >= 30:
        return random.choice(["High request frequency", "Multiple failed requests", "Elevated request rate"])
    elif status >= 400:
        return "Failed request"
    return "Normal"


def seed():
    # Always create tables first — safe to call even if they already exist
    Base.metadata.create_all(bind=engine)
    print("[OK] Tables verified / created.")

    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == "demo@apimonitor.com").first():
            print("[INFO] Database already seeded. Skipping.")
            return

        # ── Demo user ──────────────────────────────────────────────────────────
        user = User(
            email="demo@apimonitor.com",
            password_hash=hash_password("demo1234"),
            name="Demo User",
            api_key=secrets.token_hex(16),
        )
        db.add(user)
        db.flush()

        db.add(Settings(
            user_id=user.id,
            email_notifications=True,
            slack_notifications=False,
            alerts_enabled=True,
            two_factor_auth=False,
            alert_threshold=70.0,
        ))

        # ── APIs ───────────────────────────────────────────────────────────────
        api_data = [
            ("User Service API",      "https://api.example.com/users",    "Handles user management and profiles"),
            ("Payment Gateway",       "https://api.example.com/payments", "Processes payments and transactions"),
            ("Product Catalog",       "https://api.example.com/products", "Manages product listings and inventory"),
            ("Order Management",      "https://api.example.com/orders",   "Tracks and manages customer orders"),
            ("Authentication Service","https://api.example.com/auth",     "Handles login, tokens, and sessions"),
        ]
        apis = []
        for name, url, desc in api_data:
            a = API(
                name=name, base_url=url, description=desc, created_by=user.id,
                created_at=datetime.utcnow() - timedelta(days=random.randint(10, 60)),
            )
            db.add(a)
            apis.append(a)
        db.flush()

        # ── Logs ───────────────────────────────────────────────────────────────
        logs = []

        # 500 normal logs — last 8 days
        for _ in range(500):
            a = random.choice(apis)
            status = random.choice(STATUS_CODES)
            risk = round(random.uniform(0, 28), 2)
            logs.append(Log(
                api_id=a.id,
                endpoint=random.choice(ENDPOINTS),
                method=random.choice(METHODS),
                status_code=status,
                response_time=random.randint(30, 1500),
                ip_address=random.choice(IPS),
                region=random.choice(REGIONS),
                risk_score=risk,
                risk_reason=risk_reason_for(risk, status),
                timestamp=datetime.utcnow() - timedelta(
                    days=random.randint(0, 7),
                    hours=random.randint(0, 23),
                    minutes=random.randint(0, 59),
                ),
            ))

        # 30 medium-risk logs — last 48 h
        for _ in range(30):
            a = random.choice(apis)
            status = random.choice([400, 401, 403, 404])
            risk = round(random.uniform(30, 69), 2)
            logs.append(Log(
                api_id=a.id,
                endpoint=random.choice(["/api/auth/login", "/api/users", "/api/payments"]),
                method=random.choice(["POST", "GET"]),
                status_code=status,
                response_time=random.randint(40, 200),
                ip_address=f"172.16.{random.randint(0, 5)}.{random.randint(1, 50)}",
                region=random.choice(REGIONS),
                risk_score=risk,
                risk_reason=risk_reason_for(risk, status),
                timestamp=datetime.utcnow() - timedelta(
                    hours=random.randint(0, 48),
                    minutes=random.randint(0, 59),
                ),
            ))

        # 15 high-risk logs from attacker IP — last 60 min
        for _ in range(15):
            a = random.choice(apis)
            risk = round(random.uniform(72, 97), 2)
            logs.append(Log(
                api_id=a.id,
                endpoint="/api/auth/login",
                method="POST",
                status_code=401,
                response_time=random.randint(40, 80),
                ip_address="10.0.0.99",
                region="US-East",
                risk_score=risk,
                risk_reason=risk_reason_for(risk, 401),
                timestamp=datetime.utcnow() - timedelta(minutes=random.randint(1, 60)),
            ))

        db.add_all(logs)

        # ── Alerts ─────────────────────────────────────────────────────────────
        alert_rows = [
            ("error",   "High Error Rate Detected",
             "Payment Gateway API error rate exceeded 5% threshold",
             "critical", "active"),
            ("warning", "Slow Response Time",
             "User Service API response time increased to 450ms",
             "warning", "active"),
            ("success", "Issue Resolved",
             "Database connection pool has been restored to normal",
             "resolved", "resolved"),
            ("info",    "Maintenance Scheduled",
             "System maintenance scheduled for next Sunday at 2:00 AM UTC",
             "info", "active"),
            ("error",   "Rate Limit Exceeded",
             "API 'Auth Service' blocked traffic from IP 10.0.0.99. "
             "Reason: Repeated failed requests. Risk score: 88/100.",
             "critical", "active"),
            ("warning", "Elevated Risk Detected",
             "Product Catalog flagged traffic from IP 172.16.0.12. "
             "Reason: High request frequency. Risk score: 45/100.",
             "warning", "active"),
            ("success", "Deployment Successful",
             "New version v2.1.0 deployed successfully to production",
             "resolved", "resolved"),
        ]
        for i, (atype, title, msg, severity, astatus) in enumerate(alert_rows):
            db.add(Alert(
                type=atype, title=title, message=msg,
                severity=severity, status=astatus,
                created_at=datetime.utcnow() - timedelta(hours=i * 2 + 1),
            ))

        db.commit()
        print("[OK] Database seeded successfully!")
        print("   Demo login : demo@apimonitor.com")
        print("   Password   : demo1234")

    except Exception as exc:
        db.rollback()
        print(f"[ERROR] Seed failed: {exc}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
