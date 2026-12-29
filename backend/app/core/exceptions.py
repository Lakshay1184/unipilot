"""Custom exceptions for the UniPilot backend.

Provides a unified hierarchy of application exceptions with HTTP status codes,
machine-readable error codes, and structured error details.
"""

from typing import Any


class UniPilotException(Exception):
    """Base exception for all UniPilot application errors."""

    status_code: int = 500
    default_message: str = "An unexpected error occurred in UniPilot."
    error_code: str = "INTERNAL_SERVER_ERROR"

    def __init__(
        self,
        message: str | None = None,
        status_code: int | None = None,
        error_code: str | None = None,
        details: dict[str, Any] | list[Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.status_code = status_code if status_code is not None else self.status_code
        self.error_code = error_code if error_code is not None else self.error_code
        self.details = details or {}
        self.headers = headers or {}
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        """Convert exception details to serializable dictionary for JSON responses."""
        return {
            "error": {
                "code": self.error_code,
                "message": self.message,
                "details": self.details,
            }
        }


class NotFoundError(UniPilotException):
    """Raised when a requested resource is not found."""

    status_code: int = 404
    default_message: str = "Requested resource was not found."
    error_code: str = "NOT_FOUND"


class AuthenticationError(UniPilotException):
    """Raised when authentication fails or credentials are invalid."""

    status_code: int = 401
    default_message: str = "Could not validate authentication credentials."
    error_code: str = "AUTHENTICATION_FAILED"

    def __init__(
        self,
        message: str | None = None,
        status_code: int | None = None,
        error_code: str | None = None,
        details: dict[str, Any] | list[Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        default_headers = {"WWW-Authenticate": "Bearer"}
        if headers:
            default_headers.update(headers)
        super().__init__(
            message=message,
            status_code=status_code,
            error_code=error_code,
            details=details,
            headers=default_headers,
        )


class AuthorizationError(UniPilotException):
    """Raised when the user does not have permission to access a resource."""

    status_code: int = 403
    default_message: str = "You do not have permission to access this resource."
    error_code: str = "FORBIDDEN"


class ValidationError(UniPilotException):
    """Raised when incoming data fails business or schema validation."""

    status_code: int = 422
    default_message: str = "The submitted data failed validation."
    error_code: str = "VALIDATION_ERROR"


class ExternalServiceError(UniPilotException):
    """Raised when an external API or service fails (e.g. Supabase, Gemini, MMDU portal)."""

    status_code: int = 502
    default_message: str = "An error occurred while communicating with an external service."
    error_code: str = "EXTERNAL_SERVICE_ERROR"


class RateLimitError(UniPilotException):
    """Raised when a client or crawler rate limit has been exceeded."""

    status_code: int = 429
    default_message: str = "Rate limit exceeded. Please retry later."
    error_code: str = "RATE_LIMIT_EXCEEDED"
