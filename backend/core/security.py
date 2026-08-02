"""
Health O.K. – Security Utilities
==================================
JWT creation/verification, password hashing via bcrypt.
Follows OWASP best practices.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from backend.config.settings import get_settings
from backend.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

# ---------------------------------------------------------------------------
# Password Hashing
# ---------------------------------------------------------------------------

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using bcrypt (cost factor ≥ 12)."""
    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Constant-time comparison to prevent timing attacks."""
    return _pwd_context.verify(plain_password, hashed_password)


# ---------------------------------------------------------------------------
# JWT Token Management
# ---------------------------------------------------------------------------

def create_access_token(
    subject: str,
    role: str,
    expires_delta: timedelta | None = None,
) -> str:
    """
    Create a signed JWT access token.
    
    :param subject: Usually user UUID as string.
    :param role: User role string for RBAC.
    :param expires_delta: Custom TTL; defaults to settings value.
    """
    delta = expires_delta or timedelta(
        minutes=settings.jwt.access_token_expire_minutes
    )
    expire = datetime.now(timezone.utc) + delta
    payload = {
        "sub": subject,
        "role": role,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": str(uuid.uuid4()),   # Unique token ID for revocation
        "type": "access",
    }
    return jwt.encode(
        payload,
        settings.jwt.secret_key.get_secret_value(),
        algorithm=settings.jwt.algorithm,
    )


def create_refresh_token() -> tuple[str, str]:
    """
    Create a cryptographically secure refresh token.
    
    Returns:
        (raw_token, sha256_hash) — store only the hash in the DB.
    """
    raw = secrets.token_urlsafe(64)
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    return raw, token_hash


def decode_access_token(token: str) -> dict:
    """
    Decode and validate a JWT access token.
    Raises JWTError on invalid/expired tokens.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt.secret_key.get_secret_value(),
            algorithms=[settings.jwt.algorithm],
        )
        if payload.get("type") != "access":
            raise JWTError("Token type mismatch")
        return payload
    except JWTError as exc:
        logger.warning("jwt_decode_failed", error=str(exc))
        raise


def hash_refresh_token(raw_token: str) -> str:
    """Hash a raw refresh token for DB storage lookup."""
    return hashlib.sha256(raw_token.encode()).hexdigest()
