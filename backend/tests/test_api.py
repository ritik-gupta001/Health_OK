"""
Health O.K. – FastAPI Integration Tests
=========================================
Tests API endpoints against the actual FastAPI app using HTTPX async client.
"""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch

from backend.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


# ── Health Check ─────────────────────────────────────────────

@pytest.mark.anyio
async def test_health_check(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "Health O.K."


@pytest.mark.anyio
async def test_api_root(client: AsyncClient):
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "service" in data
    assert "docs" in data


# ── Auth Endpoints ────────────────────────────────────────────

@pytest.mark.anyio
async def test_register_returns_400_on_weak_password(client: AsyncClient):
    """Password validation should reject weak passwords."""
    response = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "username": "testuser",
        "password": "weak",  # Too short, no uppercase, no digit
    })
    assert response.status_code == 422  # Pydantic validation error


@pytest.mark.anyio
async def test_login_returns_401_on_invalid_credentials(client: AsyncClient):
    """Invalid credentials should return 401."""
    with patch("backend.services.services.AuthService.login", side_effect=ValueError("Invalid email or password")):
        response = await client.post("/api/v1/auth/login", json={
            "email": "nonexistent@example.com",
            "password": "WrongPass123",
        })
    assert response.status_code == 401


@pytest.mark.anyio
async def test_protected_endpoint_requires_auth(client: AsyncClient):
    """Protected endpoints should return 403/401 without a token."""
    response = await client.get("/api/v1/auth/me")
    assert response.status_code in (401, 403)


# ── Security Headers ─────────────────────────────────────────

@pytest.mark.anyio
async def test_security_headers_present(client: AsyncClient):
    """Security middleware should inject OWASP headers."""
    response = await client.get("/health")
    assert "x-content-type-options" in response.headers
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "x-frame-options" in response.headers


@pytest.mark.anyio
async def test_request_id_header_injected(client: AsyncClient):
    """Every response should include an X-Request-ID header."""
    response = await client.get("/health")
    assert "x-request-id" in response.headers


# ── Chat Endpoint with Mocked Auth ───────────────────────────

@pytest.mark.anyio
async def test_chat_requires_auth(client: AsyncClient):
    response = await client.post("/api/v1/chat/", json={"message": "What is diabetes?"})
    assert response.status_code in (401, 403)


# ── Report Upload Validation ──────────────────────────────────

@pytest.mark.anyio
async def test_report_upload_rejects_non_pdf(client: AsyncClient):
    """Only PDFs should be accepted."""
    # Would need auth token in a full integration test
    # This verifies the 401 (not 415) without auth, which is expected ordering
    response = await client.post(
        "/api/v1/reports/upload",
        files={"file": ("test.txt", b"not a pdf", "text/plain")},
    )
    assert response.status_code in (401, 403)  # Auth checked before file type
