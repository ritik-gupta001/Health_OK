"""
Health O.K. – FastAPI Dependency Providers
===========================================
All re-usable FastAPI dependencies following the Dependency Injection pattern.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db_session
from backend.core.logging import set_user_id
from backend.core.security import decode_access_token

_bearer = HTTPBearer(auto_error=True)


async def get_current_user_payload(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
) -> dict:
    """
    Validates JWT Bearer token and returns the decoded payload.
    Raises 401 on invalid or expired tokens.
    """
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing subject",
            )
        set_user_id(user_id)  # Propagate to structured logs
        return payload
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token validation failed: {str(exc)}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


async def require_admin(
    payload: Annotated[dict, Depends(get_current_user_payload)],
) -> dict:
    """RBAC guard: only allows admin users."""
    if payload.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return payload


# Type aliases for cleaner router signatures
CurrentUser = Annotated[dict, Depends(get_current_user_payload)]
AdminUser = Annotated[dict, Depends(require_admin)]
DBSession = Annotated[AsyncSession, Depends(get_db_session)]
