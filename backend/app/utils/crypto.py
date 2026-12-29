"""Encryption utilities using Fernet for protecting student PII."""

import base64
import hashlib
from typing import Any
from cryptography.fernet import Fernet, InvalidToken

try:
    from backend.app.config.settings import settings
    from backend.app.core.exceptions import ValidationError
except ImportError:
    from app.config.settings import settings
    from app.core.exceptions import ValidationError


def generate_fernet_key() -> str:
    """Generate a fresh URL-safe base64-encoded 32-byte Fernet key."""
    return Fernet.generate_key().decode("utf-8")


def _normalize_key(key: str | bytes | None = None) -> bytes:
    """Normalize a key string or bytes into a valid 32-byte base64-encoded Fernet key.

    If no key is provided, falls back to settings.ENCRYPTION_KEY.
    If the key is not already a valid 32-byte url-safe base64 string, derives one using SHA-256.
    """
    raw_key = key if key is not None else settings.ENCRYPTION_KEY

    if not raw_key:
        # Fallback to a key derived from JWT_SECRET to avoid breaking if ENCRYPTION_KEY is unset
        raw_key = settings.JWT_SECRET

    if isinstance(raw_key, str):
        key_bytes = raw_key.encode("utf-8")
    else:
        key_bytes = raw_key

    try:
        # Check if already a valid Fernet key (32 bytes base64 encoded)
        Fernet(key_bytes)
        return key_bytes
    except Exception:
        # Derive a 32-byte key via SHA-256 and urlsafe base64 encode it
        digest = hashlib.sha256(key_bytes).digest()
        return base64.urlsafe_b64encode(digest)


def get_fernet_cipher(key: str | bytes | None = None) -> Fernet:
    """Get a Fernet cipher instance initialized with a normalized key."""
    normalized_key = _normalize_key(key)
    return Fernet(normalized_key)


def encrypt_pii(data: str | bytes, key: str | bytes | None = None) -> str:
    """Encrypt sensitive student PII (e.g. Roll No, Phone, Aadhaar, Marks).

    Args:
        data: String or bytes to encrypt.
        key: Optional custom Fernet key.

    Returns:
        URL-safe encrypted ciphertext string.
    """
    if data is None:
        return ""
    if isinstance(data, str):
        data_bytes = data.encode("utf-8")
    else:
        data_bytes = data

    cipher = get_fernet_cipher(key)
    encrypted_bytes = cipher.encrypt(data_bytes)
    return encrypted_bytes.decode("utf-8")


def decrypt_pii(cipher_text: str | bytes, key: str | bytes | None = None) -> str:
    """Decrypt encrypted student PII.

    Args:
        cipher_text: Encrypted ciphertext string or bytes.
        key: Optional custom Fernet key.

    Returns:
        Decrypted UTF-8 plain string.

    Raises:
        ValidationError: If decryption fails due to invalid token or corrupted ciphertext.
    """
    if not cipher_text:
        return ""
    if isinstance(cipher_text, str):
        token_bytes = cipher_text.encode("utf-8")
    else:
        token_bytes = cipher_text

    cipher = get_fernet_cipher(key)
    try:
        decrypted_bytes = cipher.decrypt(token_bytes)
        return decrypted_bytes.decode("utf-8")
    except InvalidToken as exc:
        raise ValidationError(
            message="Failed to decrypt sensitive data: invalid or corrupted ciphertext",
            details={"error": "invalid_fernet_token"},
        ) from exc


def encrypt_dict_fields(
    payload: dict[str, Any],
    fields_to_encrypt: list[str] | set[str],
    key: str | bytes | None = None,
) -> dict[str, Any]:
    """Encrypt specific sensitive fields inside a dictionary."""
    result = dict(payload)
    for field in fields_to_encrypt:
        if field in result and result[field] is not None:
            val = result[field]
            result[field] = encrypt_pii(str(val), key=key)
    return result


def decrypt_dict_fields(
    payload: dict[str, Any],
    fields_to_decrypt: list[str] | set[str],
    key: str | bytes | None = None,
) -> dict[str, Any]:
    """Decrypt specific sensitive fields inside a dictionary."""
    result = dict(payload)
    for field in fields_to_decrypt:
        if field in result and result[field] is not None:
            val = result[field]
            result[field] = decrypt_pii(str(val), key=key)
    return result


# Aliases for unified crypto interface
encrypt_value = encrypt_pii
decrypt_value = decrypt_pii
