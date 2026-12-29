"""User and authentication schemas for UniPilot."""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.schemas.common import EmailStr


class UserRole(str, Enum):
    """User roles within the UniPilot platform."""

    STUDENT = "student"
    ADMIN = "admin"
    FACULTY = "faculty"


class UserBase(BaseModel):
    """Shared attributes for user models."""

    email: EmailStr
    full_name: str = Field(..., min_length=1, max_length=150, description="Student or user full name")

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @field_validator("full_name", mode="before")
    @classmethod
    def strip_full_name(cls, v: str) -> str:
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped:
                raise ValueError("Full name cannot be empty or whitespace only")
            return stripped
        return v


class UserCreate(UserBase):
    """Request model for creating/registering a new user."""

    password: str = Field(..., min_length=8, max_length=128, description="User plain password")

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        return v


class UserLogin(BaseModel):
    """Request model for user authentication / login."""

    email: EmailStr
    password: str = Field(..., min_length=1, description="User plain password")

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip().lower()
        return v


class UserUpdate(BaseModel):
    """Request model for updating an existing user."""

    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(None, min_length=1, max_length=150)
    password: Optional[str] = Field(None, min_length=8, max_length=128)
    is_active: Optional[bool] = None

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str):
            return v.strip().lower()
        return v


class UserResponse(BaseModel):
    """Public user response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    is_active: bool = True
    created_at: datetime
    updated_at: Optional[datetime] = None


class Token(BaseModel):
    """OAuth2 / JWT token response schema."""

    access_token: str = Field(..., description="JWT access token string")
    token_type: str = Field(default="bearer", description="Token type, typically 'bearer'")
    expires_in: Optional[int] = Field(default=None, description="Expiration time in seconds")
    refresh_token: Optional[str] = Field(default=None, description="Optional refresh token")


class TokenData(BaseModel):
    """Decoded JWT payload data schema."""

    user_id: Optional[UUID] = None
    email: Optional[str] = None
    exp: Optional[datetime] = None
