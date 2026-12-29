from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    name: str = Field(..., min_length=1, max_length=120)


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    api_key_prefix: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class GeneratedApiKeyResponse(BaseModel):
    api_key: str
    api_key_prefix: str
    message: str = "Store this key securely. It will not be shown again."


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ProfileUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    email: Optional[EmailStr] = None


class PasswordChange(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
