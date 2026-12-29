"""Authentication module for UniPilot backend.

Provides dependencies for extracting and verifying current active users,
token decoding, and token verification helpers.
"""

from typing import Annotated, Any
from fastapi import Depends
from pydantic import BaseModel, ConfigDict, Field

from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import (
    create_access_token as _create_access_token,
    decode_access_token,
    oauth2_scheme,
)
from app.database.session import AsyncSession, get_db


class TokenPayload(BaseModel):
    """Pydantic model representing decoded JWT claims."""

    model_config = ConfigDict(extra="ignore")

    sub: str = Field(description="Subject identifier (e.g., student ID or user UUID)")
    email: str | None = Field(default=None, description="User email address")
    role: str = Field(default="student", description="User role (student, faculty, admin)")
    is_active: bool = Field(default=True, description="Account active status")
    exp: int | None = Field(default=None, description="Expiration UNIX timestamp")


class CurrentUser(BaseModel):
    """Representation of the authenticated user in the request context."""

    model_config = ConfigDict(extra="ignore")

    id: str
    email: str | None = None
    role: str = "student"
    is_active: bool = True
    claims: dict[str, Any] = Field(default_factory=dict)


def create_access_token(
    subject: str | int,
    expires_delta: Any | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT access token."""
    return _create_access_token(
        subject=subject,
        expires_delta=expires_delta,
        extra_claims=extra_claims,
    )


def verify_token(token: str) -> TokenPayload:
    """Verify and parse a JWT token into a structured TokenPayload.

    Raises:
        AuthenticationError: If token is invalid or missing subject.
    """
    payload_dict = decode_access_token(token)
    sub = payload_dict.get("sub")
    if not sub:
        raise AuthenticationError(
            message="Token payload is missing 'sub' claim",
            details={"error": "missing_subject"},
        )
    return TokenPayload(**payload_dict)


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CurrentUser:
    """FastAPI dependency to retrieve the current authenticated user from token."""
    token_payload = verify_token(token)

    # In foundational setup, CurrentUser is constructed from verified token claims.
    # When ORM User model is introduced, this queries DB via db session.
    user = CurrentUser(
        id=token_payload.sub,
        email=token_payload.email,
        role=token_payload.role,
        is_active=token_payload.is_active,
        claims=token_payload.model_dump(),
    )
    return user


async def get_current_active_user(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
) -> CurrentUser:
    """FastAPI dependency to verify that the current user is active."""
    if not current_user.is_active:
        raise AuthorizationError(
            message="The user account is inactive or disabled.",
            details={"user_id": current_user.id},
        )
    return current_user
