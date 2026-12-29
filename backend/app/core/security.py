"""Security utilities for UniPilot backend.

Provides password hashing, JWT token creation/verification, field-level encryption,
and OAuth2PasswordBearer scheme.
"""

from datetime import datetime, timedelta, timezone
from typing import Any
from fastapi.security import OAuth2PasswordBearer

try:
    from passlib.context import CryptContext
    pwd_context: CryptContext | None = CryptContext(schemes=["bcrypt"], deprecated="auto")
except Exception:
    pwd_context = None

try:
    import bcrypt
except ImportError:
    bcrypt = None  # type: ignore[assignment]

try:
    from jose import JWTError, jwt
except ImportError:
    try:
        import jwt  # type: ignore[no-redef]
        from jwt.exceptions import PyJWTError as JWTError  # type: ignore[no-redef]
    except ImportError:
        jwt = None  # type: ignore[assignment]
        class JWTError(Exception):  # type: ignore[no-redef]
            pass

from app.config.settings import settings
from app.core.exceptions import AuthenticationError
from app.utils.crypto import decrypt_pii, encrypt_pii

# OAuth2 Password Bearer scheme for token extraction
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_PREFIX}/auth/login",
    scheme_name="UniPilot_OAuth2",
    auto_error=True,
)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a bcrypt hash.

    Falls back to direct bcrypt or sha256 hash if passlib is unavailable or incompatible.
    """
    if not plain_password or not hashed_password:
        return False
    if pwd_context is not None:
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception:
            pass
    if bcrypt is not None:
        try:
            return bcrypt.checkpw(
                plain_password.encode("utf-8"),
                hashed_password.encode("utf-8"),
            )
        except Exception:
            return False
    import hashlib
    return hashlib.sha256(plain_password.encode("utf-8")).hexdigest() == hashed_password


def get_password_hash(password: str) -> str:
    """Generate a bcrypt password hash.

    Falls back to direct bcrypt or sha256 hash if passlib is unavailable or incompatible.
    """
    if pwd_context is not None:
        try:
            return pwd_context.hash(password)
        except Exception:
            pass
    if bcrypt is not None:
        salt = bcrypt.gensalt()
        return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")
    import hashlib
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def create_access_token(
    subject: str | int,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT access token.

    Args:
        subject: Unique identifier for the user (e.g. user_id or email).
        expires_delta: Optional custom expiration timedelta.
        extra_claims: Optional dictionary of additional claims to embed.

    Returns:
        Encoded JWT token string.
    """
    now = datetime.now(timezone.utc)
    if expires_delta is not None:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode: dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }

    if extra_claims:
        to_encode.update(extra_claims)

    if jwt is None:
        raise RuntimeError("Neither python-jose nor PyJWT is installed.")

    encoded_jwt = jwt.encode(
        to_encode,
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    if isinstance(encoded_jwt, bytes):
        return encoded_jwt.decode("utf-8")
    return encoded_jwt


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token.

    Args:
        token: Encoded JWT string.

    Returns:
        Dictionary containing verified token claims.

    Raises:
        AuthenticationError: If the token is expired, invalid, or malformed.
    """
    if jwt is None:
        raise RuntimeError("Neither python-jose nor PyJWT is installed.")

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except JWTError as exc:
        raise AuthenticationError(
            message=f"Could not validate credentials: {str(exc)}",
            details={"error": "invalid_or_expired_token"},
        ) from exc


def encrypt_field(data: str, key: str | bytes | None = None) -> str:
    """Encrypt a sensitive field (student PII) using Fernet symmetric encryption."""
    return encrypt_pii(data, key=key)


def decrypt_field(cipher_text: str, key: str | bytes | None = None) -> str:
    """Decrypt a sensitive field (student PII) using Fernet symmetric encryption."""
    return decrypt_pii(cipher_text, key=key)
