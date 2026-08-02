"""
Health O.K. – Service Layer
=============================
Business logic lives here, NOT in the routers.
Services coordinate repositories, agents, and guardrails.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone

from langchain_core.messages import HumanMessage
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agents.healthcare_graph import AgentState, get_agent_graph
from backend.config.settings import get_settings
from backend.core.logging import get_logger
from backend.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from backend.models.domain import (
    Conversation,
    ConversationStatus,
    GuardrailEvent,
    GuardrailType,
    GuardrailSeverity,
    MedicalReport,
    Message,
    MessageRole,
    RefreshToken,
    ReportStatus,
    User,
)
from backend.schemas.schemas import (
    ChatRequest,
    ChatResponse,
    ChatSource,
    GuardrailInfo,
    TokenResponse,
    UserRegisterRequest,
)

logger = get_logger(__name__)
settings = get_settings()


# ---------------------------------------------------------------------------
# Auth Service
# ---------------------------------------------------------------------------

class AuthService:
    """
    Handles user registration, login, and token lifecycle.
    All password operations use bcrypt; tokens use signed JWTs.
    """

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def register_user(self, request: UserRegisterRequest) -> User:
        from sqlalchemy import select

        # Check duplicate email
        stmt = select(User).where(User.email == request.email, User.is_deleted == False)
        existing = (await self._db.execute(stmt)).scalar_one_or_none()
        if existing:
            raise ValueError(f"Email '{request.email}' is already registered")

        # Check duplicate username
        stmt2 = select(User).where(User.username == request.username, User.is_deleted == False)
        if (await self._db.execute(stmt2)).scalar_one_or_none():
            raise ValueError(f"Username '{request.username}' is already taken")

        user = User(
            email=request.email,
            username=request.username,
            hashed_password=hash_password(request.password.get_secret_value()),
            full_name=request.full_name,
        )
        self._db.add(user)
        await self._db.flush()  # Get the auto-assigned ID
        logger.info("user_registered", user_id=str(user.id), email=request.email)
        return user

    async def login(self, email: str, password: str) -> TokenResponse:
        from sqlalchemy import select

        stmt = select(User).where(User.email == email, User.is_deleted == False)
        user = (await self._db.execute(stmt)).scalar_one_or_none()

        if not user or not verify_password(password, user.hashed_password):
            raise ValueError("Invalid email or password")

        if not user.is_active:
            raise ValueError("Account is deactivated")

        # Issue tokens
        access_token = create_access_token(
            subject=str(user.id),
            role=user.role.value,
        )
        raw_refresh, refresh_hash = create_refresh_token()

        token_record = RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=settings.jwt.refresh_token_expire_days),
        )
        self._db.add(token_record)
        user.last_login_at = datetime.now(timezone.utc)

        logger.info("user_logged_in", user_id=str(user.id))
        return TokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in=settings.jwt.access_token_expire_minutes * 60,
        )


# ---------------------------------------------------------------------------
# Chat Service
# ---------------------------------------------------------------------------

class ChatService:
    """
    Orchestrates the full chat pipeline:
    1. Get or create conversation
    2. Run agent graph (safety → memory → RAG → LLM → output validator)
    3. Persist messages and guardrail events
    4. Return structured ChatResponse
    """

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._graph = get_agent_graph()

    async def chat(
        self,
        request: ChatRequest,
        user_id: str,
        patient_context: dict | None = None,
    ) -> ChatResponse:
        import time
        from sqlalchemy import select

        # 1. Get or create conversation
        conversation = await self._get_or_create_conversation(
            request.conversation_id, user_id
        )

        # 2. Build initial agent state
        initial_state: AgentState = {
            "messages": [HumanMessage(content=request.message)],
            "user_id": user_id,
            "conversation_id": str(conversation.id),
            "request_id": str(uuid.uuid4()),
            "input_guardrail_report": None,
            "output_guardrail_report": None,
            "blocked": False,
            "is_emergency": False,
            "requires_human_review": False,
            "retrieved_chunks": [],
            "rag_context": "",
            "patient_context": patient_context or {},
            "confidence_score": 1.0,
            "latency_ms": None,
            "prompt_tokens": None,
            "completion_tokens": None,
            "cost_usd": None,
            "final_response": None,
            "sources": [],
            "error": None,
        }

        # 3. Invoke the agent graph
        start = time.monotonic()
        final_state = await self._graph.ainvoke(
            initial_state,
            config={"configurable": {"thread_id": str(conversation.thread_id)}},
        )
        elapsed_ms = int((time.monotonic() - start) * 1000)

        # 4. Extract results
        response_text = final_state.get("final_response") or "I'm unable to process your request."
        guardrail_report = final_state.get("input_guardrail_report")
        output_report = final_state.get("output_guardrail_report")
        use_text = output_report.output_text if output_report and output_report.output_text else response_text

        guardrail_infos = []
        if guardrail_report:
            for r in guardrail_report.results:
                guardrail_infos.append(GuardrailInfo(
                    name=r.name,
                    triggered=r.triggered,
                    severity=r.severity,
                    action=r.action.value if r.triggered else None,
                ))

        sources = [
            ChatSource(
                title=s.get("title", "Medical Reference"),
                snippet=s.get("snippet"),
                confidence=s.get("confidence", 0.0),
            )
            for s in final_state.get("sources", [])
        ]

        # 5. Persist messages to DB
        user_msg = Message(
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content=request.message,
        )
        ai_msg = Message(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content=use_text,
            confidence_score=final_state.get("confidence_score"),
            prompt_tokens=final_state.get("prompt_tokens"),
            completion_tokens=final_state.get("completion_tokens"),
            latency_ms=elapsed_ms,
            cost_usd=final_state.get("cost_usd"),
            sources=[s.model_dump() for s in sources],
            guardrails_triggered=[g.model_dump() for g in guardrail_infos if g.triggered],
        )
        self._db.add_all([user_msg, ai_msg])

        # 6. Persist guardrail events for audit
        if guardrail_report:
            for result in guardrail_report.triggered_guardrails:
                event = GuardrailEvent(
                    request_id=initial_state["request_id"],
                    user_id=uuid.UUID(user_id) if user_id else None,
                    guardrail_type=GuardrailType.INPUT,
                    severity=GuardrailSeverity(result.severity),
                    trigger_name=result.name,
                    triggered=True,
                    action_taken=result.action.value,
                )
                self._db.add(event)

        if final_state.get("is_emergency"):
            conversation.status = ConversationStatus.ESCALATED

        message_id = ai_msg.id or uuid.uuid4()

        logger.info(
            "chat_complete",
            conversation_id=str(conversation.id),
            latency_ms=elapsed_ms,
            blocked=final_state.get("blocked"),
            is_emergency=final_state.get("is_emergency"),
        )

        return ChatResponse(
            conversation_id=conversation.id,
            message_id=message_id if isinstance(message_id, uuid.UUID) else uuid.uuid4(),
            content=use_text,
            confidence_score=final_state.get("confidence_score"),
            sources=sources,
            guardrails=guardrail_infos,
            requires_human_review=final_state.get("requires_human_review", False),
            is_emergency=final_state.get("is_emergency", False),
            latency_ms=elapsed_ms,
            prompt_tokens=final_state.get("prompt_tokens"),
            completion_tokens=final_state.get("completion_tokens"),
        )

    async def _get_or_create_conversation(
        self, conversation_id: uuid.UUID | None, user_id: str
    ) -> Conversation:
        from sqlalchemy import select

        if conversation_id:
            stmt = select(Conversation).where(Conversation.id == conversation_id)
            conv = (await self._db.execute(stmt)).scalar_one_or_none()
            if conv:
                return conv

        # Create new conversation with a unique LangGraph thread_id
        conv = Conversation(
            user_id=uuid.UUID(user_id),
            thread_id=str(uuid.uuid4()),
            title=None,
        )
        self._db.add(conv)
        await self._db.flush()
        return conv


# ---------------------------------------------------------------------------
# Medical Report Service
# ---------------------------------------------------------------------------

class MedicalReportService:
    """Handles PDF upload, OCR, and AI-powered report analysis."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def analyze_report(self, report_id: uuid.UUID) -> MedicalReport:
        """Trigger async analysis of an uploaded medical report."""
        from sqlalchemy import select
        import json

        stmt = select(MedicalReport).where(MedicalReport.id == report_id)
        report = (await self._db.execute(stmt)).scalar_one_or_none()
        if not report:
            raise ValueError(f"Report {report_id} not found")

        report.status = ReportStatus.PROCESSING

        try:
            extracted = await self._extract_text(report.file_path)
            analysis = await self._ai_analyze(extracted)

            report.extracted_text = extracted
            report.ai_summary = analysis.get("summary", "")
            report.biomarkers = analysis.get("biomarkers", [])
            report.abnormal_findings = analysis.get("abnormal_findings", [])
            report.recommendations = analysis.get("recommendations", [])
            report.status = ReportStatus.COMPLETE
            report.analyzed_at = datetime.utcnow()

        except Exception as exc:
            logger.error("report_analysis_failed", report_id=str(report_id), error=str(exc))
            report.status = ReportStatus.FAILED

        return report

    async def _extract_text(self, file_path: str) -> str:
        """Extract text from PDF using PyMuPDF (fitz)."""
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(file_path)
            text = "\n".join(page.get_text() for page in doc)
            doc.close()
            return text
        except Exception as exc:
            logger.error("pdf_extraction_failed", file_path=file_path, error=str(exc))
            return ""

    async def _ai_analyze(self, text: str) -> dict:
        """Send extracted text to LLM for structured analysis."""
        from langchain_openai import ChatOpenAI
        from backend.prompts.templates import build_report_analysis_prompt

        llm = ChatOpenAI(
            model=settings.llm.primary_model,
            temperature=0,  # Zero temp for factual extraction
            api_key=settings.llm.openai_api_key.get_secret_value(),
        )
        prompt = build_report_analysis_prompt(text[:6000])  # Limit to avoid token overflow
        response = await llm.ainvoke(prompt)

        try:
            # Strip markdown code fences if present
            raw = response.content.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            return json.loads(raw)
        except Exception:
            return {
                "summary": response.content,
                "biomarkers": [],
                "abnormal_findings": [],
                "recommendations": [],
            }
