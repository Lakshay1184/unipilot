"""Common schemas, base models, and generic response wrappers for UniPilot."""

from datetime import datetime, timezone
from typing import Annotated, Any, Generic, Optional, TypeVar
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")

# Graceful fallback for EmailStr when email-validator is not installed
try:
    from pydantic import EmailStr as _EmailStr

    class _EmailProbe(BaseModel):
        val: _EmailStr

    EmailStr = _EmailStr
except Exception:  # pragma: no cover
    EmailStr = Annotated[
        str,
        Field(
            pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$",
            max_length=255,
            description="Valid email address",
        ),
    ]


class BaseSchema(BaseModel):
    """Base schema for API requests and standard models."""

    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
    )


class ORMBaseSchema(BaseSchema):
    """Base schema for models loaded from ORM / database entities."""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        str_strip_whitespace=True,
    )


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated envelope for list endpoints."""

    model_config = ConfigDict(from_attributes=True)

    items: list[T] = Field(default_factory=list, description="List of items for current page")
    total: int = Field(ge=0, description="Total number of items matching the query")
    page: int = Field(ge=1, default=1, description="Current page number (1-indexed)")
    page_size: int = Field(ge=1, default=10, description="Number of items per page")
    pages: int = Field(ge=0, default=0, description="Total number of pages")


class ErrorResponse(BaseModel):
    """Standard error response structure."""

    model_config = ConfigDict(from_attributes=True)

    detail: Any = Field(..., description="Error message or validation details")
    error_code: str = Field(..., description="Application error code identifying the error type")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the error occurred (UTC)",
    )


class HealthResponse(BaseModel):
    """Health check response schema."""

    model_config = ConfigDict(from_attributes=True)

    status: str = Field(default="healthy", description="Overall service status (healthy, degraded, unhealthy)")
    database: str = Field(default="connected", description="Database connection status")
    redis: str = Field(default="connected", description="Redis connection status")
    version: str = Field(default="1.0.0", description="UniPilot backend version")


class SuccessResponse(BaseModel, Generic[T]):
    """Standard generic success wrapper."""

    model_config = ConfigDict(from_attributes=True)

    message: str = Field(default="Operation completed successfully", description="Status message")
    data: Optional[T] = Field(default=None, description="Optional payload returned by the operation")
    success: bool = Field(default=True, description="Boolean flag indicating success")
