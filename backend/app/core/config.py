import os
from dataclasses import dataclass
from dotenv import load_dotenv

# Resolve .env relative to this file's location (backend/app/core/ -> backend/.env)
_env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
load_dotenv(dotenv_path=_env_path)

_INSECURE_SECRET_PLACEHOLDERS = {
    "",
    "supersecretkey123",
    "supersecretkey123changeinproduction",
    "your-super-secret-jwt-key-change-this-in-production",
    "changeme",
    "secret",
}


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_csv(value: str | None, default: list[str]) -> list[str]:
    if not value or not value.strip():
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class AppConfig:
    ENVIRONMENT: str
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int
    CORS_ORIGINS: list[str]
    AUTO_CREATE_TABLES: bool
    TRUST_PROXY_HEADERS: bool
    SQL_ECHO: bool
    # Configurable risk & alerting defaults
    RISK_WARNING_THRESHOLD: float
    RISK_BLOCK_THRESHOLD: float
    ALERT_COOLDOWN_SECONDS: int
    DEFAULT_FREQ_WINDOW_SECONDS: int
    DEFAULT_ERROR_WINDOW_SECONDS: int
    DEFAULT_SPIKE_WINDOW_SECONDS: int


def load_config() -> AppConfig:
    environment = os.getenv("ENVIRONMENT", "development").strip().lower()
    if environment not in {"development", "production", "test"}:
        raise RuntimeError(
            f"Invalid ENVIRONMENT='{environment}'. Must be one of: development, production, test."
        )

    database_url = os.getenv("DATABASE_URL", "").strip()
    secret_key = os.getenv("SECRET_KEY", "").strip()
    algorithm = os.getenv("ALGORITHM", "HS256").strip()

    try:
        expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    except ValueError as exc:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be an integer.") from exc

    if expire_minutes <= 0:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be greater than 0.")

    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is required. Copy backend/.env.example to backend/.env and configure it."
        )

    if not secret_key:
        raise RuntimeError(
            "SECRET_KEY is required. Generate a strong secret and set it in backend/.env."
        )

    if environment == "production":
        if secret_key.lower() in _INSECURE_SECRET_PLACEHOLDERS or len(secret_key) < 32:
            raise RuntimeError(
                "In production, SECRET_KEY must be at least 32 characters and not use a placeholder value."
            )

    cors_origins = _parse_csv(
        os.getenv("CORS_ORIGINS"),
        default=["http://localhost:5173", "http://127.0.0.1:5173"],
    )
    if environment == "production" and "*" in cors_origins:
        raise RuntimeError("Wildcard CORS_ORIGINS ('*') is not permitted in production.")

    default_auto_create = environment == "development"
    return AppConfig(
        ENVIRONMENT=environment,
        DATABASE_URL=database_url,
        SECRET_KEY=secret_key,
        ALGORITHM=algorithm,
        ACCESS_TOKEN_EXPIRE_MINUTES=expire_minutes,
        CORS_ORIGINS=cors_origins,
        AUTO_CREATE_TABLES=_parse_bool(os.getenv("AUTO_CREATE_TABLES"), default_auto_create),
        TRUST_PROXY_HEADERS=_parse_bool(os.getenv("TRUST_PROXY_HEADERS"), False),
        SQL_ECHO=_parse_bool(os.getenv("SQL_ECHO"), False),
        RISK_WARNING_THRESHOLD=float(os.getenv("RISK_WARNING_THRESHOLD", "30")),
        RISK_BLOCK_THRESHOLD=float(os.getenv("RISK_BLOCK_THRESHOLD", "70")),
        ALERT_COOLDOWN_SECONDS=int(os.getenv("ALERT_COOLDOWN_SECONDS", "300")),
        DEFAULT_FREQ_WINDOW_SECONDS=int(os.getenv("DEFAULT_FREQ_WINDOW_SECONDS", "60")),
        DEFAULT_ERROR_WINDOW_SECONDS=int(os.getenv("DEFAULT_ERROR_WINDOW_SECONDS", "300")),
        DEFAULT_SPIKE_WINDOW_SECONDS=int(os.getenv("DEFAULT_SPIKE_WINDOW_SECONDS", "10")),
    )


config = load_config()

# Backwards-compatible module-level exports
ENVIRONMENT: str = config.ENVIRONMENT
DATABASE_URL: str = config.DATABASE_URL
SECRET_KEY: str = config.SECRET_KEY
ALGORITHM: str = config.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES: int = config.ACCESS_TOKEN_EXPIRE_MINUTES
CORS_ORIGINS: list[str] = config.CORS_ORIGINS
