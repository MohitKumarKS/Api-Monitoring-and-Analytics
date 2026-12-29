from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import config
from app.core.deps import get_current_user
from app.database import get_db
from app.services.redis_limiter import check_rate_limit
from app.models.user import User
from app.models.settings import Settings
from app.schemas.user import (
    GeneratedApiKeyResponse,
    LoginRequest,
    PasswordChange,
    ProfileUpdate,
    TokenResponse,
    UserCreate,
    UserOut,
)
from app.core.security import (
    create_access_token,
    generate_raw_api_key,
    hash_password,
    verify_password,
)
from app.core.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = (
        request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if config.TRUST_PROXY_HEADERS and request.headers.get("x-forwarded-for")
        else (request.client.host if request.client else "127.0.0.1")
    )
    decision = check_rate_limit(
        key=f"rl:login:{client_ip}",
        limit=config.LOGIN_RATE_LIMIT_PER_MINUTE,
        window_seconds=60,
        use_memory_fallback=True,
    )
    if decision.service_unavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Rate limiting backend unavailable.",
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later.",
            headers={"Retry-After": str(max(1, decision.retry_after_seconds))},
        )

    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token({"sub": str(user.id)})
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    _, key_prefix, key_hash = generate_raw_api_key()
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        api_key_hash=key_hash,
        api_key_prefix=key_prefix,
    )
    db.add(user)
    db.flush()
    db.add(Settings(user_id=user.id))
    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": str(user.id)})
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=UserOut)
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.email is not None:
        new_email = payload.email.lower()
        existing = (
            db.query(User)
            .filter(User.email == new_email, User.id != current_user.id)
            .first()
        )
        if existing:
            raise HTTPException(status_code=400, detail="Email already in use")
        current_user.email = new_email

    if payload.name is not None:
        current_user.name = payload.name.strip()

    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/change-password")
def change_password(
    payload: PasswordChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    if payload.new_password == payload.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from current password",
        )
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully"}


@router.post("/generate-api-key", response_model=GeneratedApiKeyResponse)
def generate_api_key(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    raw_key, key_prefix, key_hash = generate_raw_api_key()
    current_user.api_key_hash = key_hash
    current_user.api_key_prefix = key_prefix
    db.commit()
    return {
        "api_key": raw_key,
        "api_key_prefix": key_prefix,
        "message": "Store this key securely. It will not be shown again.",
    }
