"""Pytest configuration and shared fixtures for Health O.K. backend tests."""

from __future__ import annotations

import asyncio
import uuid
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock, patch

# ── Event Loop ───────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop_policy():
    """Use default asyncio event loop policy."""
    return asyncio.DefaultEventLoopPolicy()


# ── Mock Settings (avoids needing real .env in CI) ───────────

@pytest.fixture(autouse=True)
def mock_settings(monkeypatch):
    """Inject test-safe environment variables before any import of settings."""
    env_overrides = {
        "OPENAI_API_KEY": "sk-test-placeholder-key",
        "JWT_SECRET_KEY": "test-secret-key-must-be-at-least-32-characters-long",
        "DB_HOST": "localhost",
        "DB_NAME": "healthok_test",
        "DB_USER": "healthok_user",
        "DB_PASSWORD": "healthok_test_pass",
        "ENVIRONMENT": "test",
        "DEBUG": "false",
        "LANGSMITH_TRACING_ENABLED": "false",
    }
    for key, val in env_overrides.items():
        monkeypatch.setenv(key, val)


# ── FastAPI Test Client ──────────────────────────────────────

@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP client wired to the FastAPI app (no real server)."""
    # Patch DB session so tests don't need a real PostgreSQL
    with patch("backend.core.database.get_db_session") as mock_db:
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_db.return_value = mock_session

        from backend.main import app
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as ac:
            yield ac


# ── Auth Helper ──────────────────────────────────────────────

@pytest.fixture
def test_user_payload():
    """A mock JWT payload simulating a logged-in user."""
    return {
        "sub": str(uuid.uuid4()),
        "role": "patient",
        "type": "access",
    }


@pytest.fixture
def test_admin_payload():
    """A mock JWT payload simulating an admin user."""
    return {
        "sub": str(uuid.uuid4()),
        "role": "admin",
        "type": "access",
    }


@pytest.fixture
def auth_headers(test_user_payload):
    """Generate valid JWT bearer headers for test user."""
    from backend.core.security import create_access_token
    token = create_access_token(
        subject=test_user_payload["sub"],
        role=test_user_payload["role"],
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_auth_headers(test_admin_payload):
    """Generate valid JWT bearer headers for admin user."""
    from backend.core.security import create_access_token
    token = create_access_token(
        subject=test_admin_payload["sub"],
        role=test_admin_payload["role"],
    )
    return {"Authorization": f"Bearer {token}"}
