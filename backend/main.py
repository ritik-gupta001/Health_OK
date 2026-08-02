"""
Health O.K. – FastAPI Application Entry Point
===============================================
Production-grade FastAPI app with:
  - OpenAPI docs
  - CORS (configurable origins)
  - Middleware stack
  - Lifespan events (DB init, LangSmith)
  - Versioned routing
  - Global exception handlers
"""

from __future__ import annotations

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routers import (
    admin_router,
    auth_router,
    chat_router,
    health_router,
    reports_router,
)
from backend.config.settings import get_settings
from backend.core.logging import configure_logging, get_logger
from backend.middleware.middleware import (
    RequestIDMiddleware,
    RequestLoggingMiddleware,
    SecurityHeadersMiddleware,
)

settings = get_settings()
configure_logging(settings.app.log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup / shutdown lifecycle events.
    Runs before first request, cleans up on shutdown.
    """
    logger.info(
        "health_ok_starting",
        version=settings.app.app_version,
        environment=settings.app.environment,
    )

    # Configure LangSmith tracing if enabled
    if settings.langsmith.tracing_enabled and settings.langsmith.api_key:
        import os
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_API_KEY"] = settings.langsmith.api_key.get_secret_value()
        os.environ["LANGCHAIN_PROJECT"] = settings.langsmith.project
        logger.info("langsmith_tracing_enabled", project=settings.langsmith.project)

    yield  # Application is running

    logger.info("health_ok_shutdown")


def create_app() -> FastAPI:
    """Application factory — creates and configures the FastAPI instance."""

    app = FastAPI(
        title="Health O.K. API",
        description=(
            "Production-Grade AI Healthcare Platform. "
            "Multi-agent LangGraph pipeline with enterprise guardrails, "
            "RAG over medical knowledge, and comprehensive observability."
        ),
        version=settings.app.app_version,
        docs_url=f"{settings.app.api_prefix}/docs",
        redoc_url=f"{settings.app.api_prefix}/redoc",
        openapi_url=f"{settings.app.api_prefix}/openapi.json",
        lifespan=lifespan,
    )

    # ── Middleware Stack (outermost to innermost) ──────────────────────────
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.app.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    # ── API Routers ────────────────────────────────────────────────────────
    prefix = settings.app.api_prefix
    app.include_router(auth_router, prefix=prefix)
    app.include_router(chat_router, prefix=prefix)
    app.include_router(reports_router, prefix=prefix)
    app.include_router(health_router, prefix=prefix)
    app.include_router(admin_router, prefix=prefix)

    # ── Health Check ──────────────────────────────────────────────────────
    @app.get("/health", tags=["System"], summary="API health check")
    async def health_check() -> dict:
        return {
            "status": "healthy",
            "service": settings.app.app_name,
            "version": settings.app.app_version,
            "environment": settings.app.environment,
        }

    @app.get("/", tags=["System"], summary="API root")
    async def root() -> dict:
        return {
            "service": settings.app.app_name,
            "version": settings.app.app_version,
            "docs": f"{prefix}/docs",
        }

    # ── Global Exception Handlers ─────────────────────────────────────────
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "unhandled_exception",
            path=request.url.path,
            method=request.method,
            error=str(exc),
            exc_info=True,
        )
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "message": "An internal server error occurred. Please try again later.",
                "request_id": request.headers.get("X-Request-ID", ""),
            },
        )

    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.app.debug,
        log_config=None,  # Use our structlog config instead
        workers=1,        # Use Gunicorn for multi-worker in production
    )
