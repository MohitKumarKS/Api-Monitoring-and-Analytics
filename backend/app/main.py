from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine
from app.models import User, API, Log, Alert, Settings  # noqa: F401 — ensures models are registered
from app.database import Base
from app.routes import auth, apis, logs, dashboard, analytics, alerts, settings

# Create all tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(title="API Monitor", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(apis.router)
app.include_router(logs.router)
app.include_router(dashboard.router)
app.include_router(analytics.router)
app.include_router(alerts.router)
app.include_router(settings.router)


@app.get("/health")
def health():
    return {"status": "ok", "version": "2.0.0"}
