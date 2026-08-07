"""
Health O.K. – API Routers
===========================
All routers follow REST conventions under /api/v1/
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from backend.api.dependencies import AdminUser, CurrentUser, DBSession
from backend.core.logging import get_logger
from backend.schemas.schemas import (
    APIResponse,
    ChatRequest,
    ChatResponse,
    ReportAnalysisResponse,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
    VitalRecordCreate,
    VitalRecordResponse,
)
from backend.services.services import AuthService, ChatService, MedicalReportService

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Auth Router
# ---------------------------------------------------------------------------

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])


@auth_router.post(
    "/register",
    response_model=APIResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(request: UserRegisterRequest, db: DBSession) -> APIResponse:
    """Register a new patient account with email/password."""
    service = AuthService(db)
    try:
        user = await service.register_user(request)
        return APIResponse(
            success=True,
            message="Registration successful. Please verify your email.",
            data={"user_id": str(user.id)},
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@auth_router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and receive JWT tokens",
)
async def login(request: UserLoginRequest, db: DBSession) -> TokenResponse:
    """Authenticate user and return access + refresh tokens."""
    service = AuthService(db)
    try:
        return await service.login(request.email, request.password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


@auth_router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
async def get_me(current_user: CurrentUser, db: DBSession) -> UserResponse:
    """Return the currently authenticated user's profile."""
    from sqlalchemy import select

    from backend.models.domain import User

    user_id = current_user["sub"]
    stmt = select(User).where(User.id == uuid.UUID(user_id), User.is_deleted.is_(False))
    user = (await db.execute(stmt)).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return UserResponse.model_validate(user)


# ---------------------------------------------------------------------------
# Chat Router
# ---------------------------------------------------------------------------

chat_router = APIRouter(prefix="/chat", tags=["Healthcare Chat"])


@chat_router.post(
    "/",
    response_model=ChatResponse,
    summary="Send a message to the healthcare AI assistant",
)
async def chat(
    request: ChatRequest,
    current_user: CurrentUser,
    db: DBSession,
) -> ChatResponse:
    """
    Main chat endpoint. Runs the full LangGraph pipeline:
    Safety → Memory → RAG → LLM → Output Validation.
    """
    service = ChatService(db)
    return await service.chat(request, user_id=current_user["sub"])


@chat_router.get(
    "/conversations",
    summary="List user conversations",
)
async def list_conversations(current_user: CurrentUser, db: DBSession) -> list[dict]:
    """Return all conversations for the authenticated user."""
    from sqlalchemy import select

    from backend.models.domain import Conversation

    stmt = (
        select(Conversation)
        .where(Conversation.user_id == uuid.UUID(current_user["sub"]))
        .order_by(Conversation.updated_at.desc())
        .limit(50)
    )
    convs = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(c.id),
            "title": c.title,
            "status": c.status.value,
            "created_at": c.created_at.isoformat(),
        }
        for c in convs
    ]


@chat_router.get(
    "/conversations/{conversation_id}",
    summary="Get conversation messages",
)
async def get_conversation_messages(
    conversation_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
) -> list[dict]:
    """Return all messages for a specific conversation of the authenticated user."""
    from sqlalchemy import select

    from backend.models.domain import Conversation, Message

    stmt = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.user_id == uuid.UUID(current_user["sub"]),
    )
    conv = (await db.execute(stmt)).scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msg_stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
    )
    msgs = (await db.execute(msg_stmt)).scalars().all()
    return [
        {
            "id": str(m.id),
            "role": m.role,
            "content": m.content,
            "created_at": m.created_at.isoformat(),
        }
        for m in msgs
    ]


# ---------------------------------------------------------------------------
# Medical Reports Router
# ---------------------------------------------------------------------------

reports_router = APIRouter(prefix="/reports", tags=["Medical Reports"])


@reports_router.post(
    "/upload",
    response_model=APIResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload a medical report PDF for AI analysis",
)
async def upload_report(
    current_user: CurrentUser,
    db: DBSession,
    file: UploadFile = File(..., description="Medical report PDF (max 20MB)"),
) -> APIResponse:
    """
    Upload a medical report. Analysis happens asynchronously.
    Supported formats: PDF
    """
    import os

    import aiofiles

    if file.content_type not in ("application/pdf",):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PDF files are supported",
        )

    file_size = 0
    upload_dir = "./uploads"
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, f"{uuid.uuid4()}_{file.filename}")

    async with aiofiles.open(file_path, "wb") as f:
        while chunk := await file.read(65536):   # 64KB chunks
            file_size += len(chunk)
            if file_size > 20 * 1024 * 1024:     # 20MB limit
                os.remove(file_path)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="File exceeds 20MB limit",
                )
            await f.write(chunk)

    from backend.models.domain import MedicalReport

    report = MedicalReport(
        user_id=uuid.UUID(current_user["sub"]),
        filename=file.filename or "report.pdf",
        file_path=file_path,
    )
    db.add(report)
    await db.flush()

    # Queue async analysis (in production: send to Celery/RQ task queue)
    service = MedicalReportService(db)
    import asyncio
    asyncio.create_task(service.analyze_report(report.id))

    logger.info("report_uploaded", report_id=str(report.id), size_bytes=file_size)
    return APIResponse(
        success=True,
        message="Report uploaded and queued for AI analysis",
        data={"report_id": str(report.id)},
    )


@reports_router.get(
    "/{report_id}",
    response_model=ReportAnalysisResponse,
    summary="Get medical report analysis results",
)
async def get_report(
    report_id: uuid.UUID,
    current_user: CurrentUser,
    db: DBSession,
) -> ReportAnalysisResponse:
    """Retrieve the AI analysis results for a specific report."""
    from sqlalchemy import select

    from backend.models.domain import MedicalReport

    stmt = select(MedicalReport).where(
        MedicalReport.id == report_id,
        MedicalReport.user_id == uuid.UUID(current_user["sub"]),
    )
    report = (await db.execute(stmt)).scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    return ReportAnalysisResponse.model_validate(report)


# ---------------------------------------------------------------------------
# Health Dashboard Router
# ---------------------------------------------------------------------------

health_router = APIRouter(prefix="/health-dashboard", tags=["Health Dashboard"])


@health_router.post(
    "/vitals",
    response_model=VitalRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a new vital measurement",
)
async def record_vital(
    record: VitalRecordCreate,
    current_user: CurrentUser,
    db: DBSession,
) -> VitalRecordResponse:
    """Record a new vital sign entry (BP, glucose, weight, etc.)."""
    from sqlalchemy import select

    from backend.models.domain import PatientProfile, VitalRecord

    stmt = select(PatientProfile).where(
        PatientProfile.user_id == uuid.UUID(current_user["sub"])
    )
    profile = (await db.execute(stmt)).scalar_one_or_none()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient profile not found. Please create a profile first.",
        )

    vital = VitalRecord(profile_id=profile.id, **record.model_dump(exclude_none=True))
    db.add(vital)
    await db.flush()
    return VitalRecordResponse.model_validate(vital)


@health_router.get(
    "/vitals",
    response_model=list[VitalRecordResponse],
    summary="Get historical vital records",
)
async def get_vitals(
    current_user: CurrentUser,
    db: DBSession,
    limit: int = 30,
) -> list[VitalRecordResponse]:
    """Return the last N vital records for the authenticated patient."""
    from sqlalchemy import select

    from backend.models.domain import PatientProfile, VitalRecord

    stmt = (
        select(VitalRecord)
        .join(PatientProfile, VitalRecord.profile_id == PatientProfile.id)
        .where(PatientProfile.user_id == uuid.UUID(current_user["sub"]))
        .order_by(VitalRecord.recorded_at.desc())
        .limit(limit)
    )
    records = (await db.execute(stmt)).scalars().all()
    return [VitalRecordResponse.model_validate(r) for r in records]


# ---------------------------------------------------------------------------
# Admin Router
# ---------------------------------------------------------------------------

admin_router = APIRouter(prefix="/admin", tags=["Admin"])


@admin_router.get(
    "/guardrail-events",
    summary="View guardrail trigger events (Admin only)",
)
async def get_guardrail_events(
    admin: AdminUser,
    db: DBSession,
    limit: int = 100,
) -> list[dict]:
    """Admin-only: view recent guardrail trigger events for safety monitoring."""
    from sqlalchemy import select

    from backend.models.domain import GuardrailEvent

    stmt = (
        select(GuardrailEvent)
        .order_by(GuardrailEvent.created_at.desc())
        .limit(limit)
    )
    events = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(e.id),
            "trigger_name": e.trigger_name,
            "severity": e.severity.value,
            "action_taken": e.action_taken,
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]


@admin_router.get(
    "/stats",
    summary="Platform usage statistics (Admin only)",
)
async def get_stats(admin: AdminUser, db: DBSession) -> dict:
    """Return high-level platform statistics for the admin dashboard."""
    from sqlalchemy import func, select

    from backend.models.domain import GuardrailEvent, Message, User

    user_count = (await db.execute(select(func.count(User.id)))).scalar() or 0
    msg_count = (await db.execute(select(func.count(Message.id)))).scalar() or 0
    guardrail_count = (
        await db.execute(
            select(func.count(GuardrailEvent.id)).where(GuardrailEvent.triggered.is_(True))
        )
    ).scalar() or 0

    return {
        "total_users": user_count,
        "total_messages": msg_count,
        "guardrail_triggers": guardrail_count,
    }
