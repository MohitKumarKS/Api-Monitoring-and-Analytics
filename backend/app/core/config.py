import os
from dotenv import load_dotenv

# Resolve .env relative to this file's location (backend/app/core/ → backend/.env)
_env_path = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
load_dotenv(dotenv_path=os.path.abspath(_env_path))

DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://postgres:password@localhost:5432/api_monitoring")
SECRET_KEY: str = os.getenv("SECRET_KEY", "supersecretkey123")
ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
