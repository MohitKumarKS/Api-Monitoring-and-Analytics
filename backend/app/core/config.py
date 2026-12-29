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
    # Gateway / reverse-proxy defaults
    GATEWAY_TIMEOUT_SECONDS: float
    GATEWAY_MAX_BODY_BYTES: int
    GATEWAY_ALLOWED_LOCAL_HOSTS: tuple[str, ...]
    GATEWAY_ALLOW_LOCAL_IN_DEV: bool
    # Redis & advanced rate limiting defaults (Phase 4)
    REDIS_URL: str
    REDIS_FAILURE_POLICY: str
    LOGIN_RATE_LIMIT_PER_MINUTE: int
    DEFAULT_API_RATE_LIMIT_RPM: int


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
    local_hosts_raw = _parse_csv(
        os.getenv("GATEWAY_ALLOWED_LOCAL_HOSTS"),
        default=[],
    )
    # In production, never allow local/loopback targets via dev allowlist
    allow_local_in_dev = (
        False
        if environment == "production"
        else _parse_bool(os.getenv("GATEWAY_ALLOW_LOCAL_IN_DEV"), False)
    )
    allowed_local_hosts = (
        () if environment == "production" else tuple(h.lower() for h in local_hosts_raw)
    )

    gateway_timeout = float(os.getenv("GATEWAY_TIMEOUT_SECONDS", "10.0"))
    if gateway_timeout <= 0 or gateway_timeout > 60:
        raise RuntimeError("GATEWAY_TIMEOUT_SECONDS must be between 0 and 60.")

    gateway_max_body = int(os.getenv("GATEWAY_MAX_BODY_BYTES", str(5 * 1024 * 1024)))
    if gateway_max_body <= 0:
        raise RuntimeError("GATEWAY_MAX_BODY_BYTES must be positive.")

    redis_url = os.getenv("REDIS_URL", "").strip()
    redis_failure_policy = os.getenv("REDIS_FAILURE_POLICY", "db_fallback").strip().lower()
    if redis_failure_policy not in {"db_fallback", "fail_closed", "fail_open"}:
        raise RuntimeError(
            "Invalid REDIS_FAILURE_POLICY. Must be one of: db_fallback, fail_closed, fail_open."
        )
    login_rl = int(os.getenv("LOGIN_RATE_LIMIT_PER_MINUTE", "10"))
    if login_rl <= 0:
        raise RuntimeError("LOGIN_RATE_LIMIT_PER_MINUTE must be positive.")
    default_api_rl = int(os.getenv("DEFAULT_API_RATE_LIMIT_RPM", "120"))
    if default_api_rl <= 0:
        raise RuntimeError("DEFAULT_API_RATE_LIMIT_RPM must be positive.")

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
        GATEWAY_TIMEOUT_SECONDS=gateway_timeout,
        GATEWAY_MAX_BODY_BYTES=gateway_max_body,
        GATEWAY_ALLOWED_LOCAL_HOSTS=allowed_local_hosts,
        GATEWAY_ALLOW_LOCAL_IN_DEV=allow_local_in_dev,
        REDIS_URL=redis_url,
        REDIS_FAILURE_POLICY=redis_failure_policy,
        LOGIN_RATE_LIMIT_PER_MINUTE=login_rl,
        DEFAULT_API_RATE_LIMIT_RPM=default_api_rl,
    )


config = load_config()

# Backwards-compatible module-level exports
ENVIRONMENT: str = config.ENVIRONMENT
DATABASE_URL: str = config.DATABASE_URL
SECRET_KEY: str = config.SECRET_KEY
ALGORITHM: str = config.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES: int = config.ACCESS_TOKEN_EXPIRE_MINUTES
CORS_ORIGINS: list[str] = config.CORS_ORIGINS
