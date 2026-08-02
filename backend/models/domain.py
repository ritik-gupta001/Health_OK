"""
Health O.K. – Domain Models (SQLAlchemy ORM)
============================================
All tables follow clean naming conventions.
TimestampMixin and SoftDeleteMixin are reused via multiple inheritance.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, relationship
import enum


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


# ---------------------------------------------------------------------------
# Mixins
# ---------------------------------------------------------------------------
# NOTE: attributes below intentionally have NO type annotation (just
# `name = Column(...)`), which is the legacy SQLAlchemy declarative style.
# SQLAlchemy 2.0's Annotated Declarative form only kicks in (and requires
# `Mapped[...]`) when an attribute IS annotated, so leaving these unannotated
# keeps them mapped the classic way without needing `Mapped[]`/`mapped_column`.

class TimestampMixin:
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SoftDeleteMixin:
    is_deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class UserRole(str, enum.Enum):
    PATIENT = "patient"
    DOCTOR = "doctor"
    ADMIN = "admin"


class ConversationStatus(str, enum.Enum):
    ACTIVE = "active"
    CLOSED = "closed"
    ESCALATED = "escalated"  # Human-in-the-loop escalation


class MessageRole(str, enum.Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class GuardrailType(str, enum.Enum):
    INPUT = "input"
    OUTPUT = "output"
    MEDICAL = "medical"
    MENTAL_HEALTH = "mental_health"
    PRIVACY = "privacy"


class GuardrailSeverity(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ReportStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETE = "complete"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# User & Auth
# ---------------------------------------------------------------------------

class User(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "users"

    id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(200), nullable=True)
    role = Column(
        Enum(UserRole, native_enum=False, values_callable=lambda e: [m.value for m in e]),
        default=UserRole.PATIENT, nullable=False
    )
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    profile = relationship("PatientProfile", back_populates="user", uselist=False)
    conversations = relationship("Conversation", back_populates="user")
    reports = relationship("MedicalReport", back_populates="user")
    refresh_tokens = relationship("RefreshToken", back_populates="user")


class RefreshToken(Base, TimestampMixin):
    __tablename__ = "refresh_tokens"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    token_hash = Column(String(255), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_revoked = Column(Boolean, default=False, nullable=False)
    device_info = Column(String(255), nullable=True)

    user = relationship("User", back_populates="refresh_tokens")


# ---------------------------------------------------------------------------
# Patient Profile
# ---------------------------------------------------------------------------

class PatientProfile(Base, TimestampMixin):
    __tablename__ = "patient_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id"), unique=True, nullable=False
    )
    age = Column(Integer, nullable=True)
    gender = Column(String(20), nullable=True)
    blood_type = Column(String(5), nullable=True)
    height_cm = Column(Float, nullable=True)
    weight_kg = Column(Float, nullable=True)
    allergies = Column(JSONB, default=list)        # ["penicillin", "aspirin"]
    chronic_conditions = Column(JSONB, default=list)
    current_medications = Column(JSONB, default=list)
    emergency_contact = Column(JSONB, nullable=True)

    user = relationship("User", back_populates="profile")
    vitals_history = relationship("VitalRecord", back_populates="profile")


class VitalRecord(Base, TimestampMixin):
    __tablename__ = "vital_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id = Column(
        UUID(as_uuid=True), ForeignKey("patient_profiles.id"), nullable=False
    )
    recorded_at = Column(DateTime(timezone=True), server_default=func.now())
    systolic_bp = Column(Integer, nullable=True)     # mmHg
    diastolic_bp = Column(Integer, nullable=True)    # mmHg
    heart_rate = Column(Integer, nullable=True)      # bpm
    blood_glucose = Column(Float, nullable=True)     # mg/dL
    weight_kg = Column(Float, nullable=True)
    temperature_c = Column(Float, nullable=True)
    oxygen_saturation = Column(Float, nullable=True) # SpO2 %

    profile = relationship("PatientProfile", back_populates="vitals_history")


# ---------------------------------------------------------------------------
# Conversations & Messages
# ---------------------------------------------------------------------------

class Conversation(Base, TimestampMixin):
    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    title = Column(String(255), nullable=True)
    status = Column(
        Enum(ConversationStatus, native_enum=False, values_callable=lambda e: [m.value for m in e]),
        default=ConversationStatus.ACTIVE, nullable=False
    )
    # LangGraph thread ID for state persistence
    thread_id = Column(String(255), unique=True, nullable=False, index=True)
    extra_metadata = Column("metadata", JSONB, default=dict)

    user = relationship("User", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", order_by="Message.created_at")


class Message(Base, TimestampMixin):
    __tablename__ = "messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(
        UUID(as_uuid=True), ForeignKey("conversations.id"), nullable=False
    )
    role = Column(Enum(MessageRole, native_enum=False, values_callable=lambda e: [m.value for m in e]), nullable=False)
    content = Column(Text, nullable=False)
    # AI evaluation metadata
    confidence_score = Column(Float, nullable=True)
    faithfulness_score = Column(Float, nullable=True)
    hallucination_score = Column(Float, nullable=True)
    prompt_tokens = Column(Integer, nullable=True)
    completion_tokens = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=True)
    cost_usd = Column(Float, nullable=True)
    sources = Column(JSONB, default=list)           # RAG citations
    guardrails_triggered = Column(JSONB, default=list)

    conversation = relationship("Conversation", back_populates="messages")


# ---------------------------------------------------------------------------
# Medical Reports
# ---------------------------------------------------------------------------

class MedicalReport(Base, TimestampMixin):
    __tablename__ = "medical_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    report_type = Column(String(100), nullable=True)  # Blood Test, MRI, etc.
    status = Column(
        Enum(ReportStatus, native_enum=False, values_callable=lambda e: [m.value for m in e]),
        default=ReportStatus.PENDING, nullable=False
    )
    extracted_text = Column(Text, nullable=True)
    biomarkers = Column(JSONB, default=dict)          # {"glucose": {"value": 120, "unit": "mg/dL", "status": "high"}}
    ai_summary = Column(Text, nullable=True)
    abnormal_findings = Column(JSONB, default=list)
    recommendations = Column(JSONB, default=list)
    analyzed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="reports")


# ---------------------------------------------------------------------------
# Guardrail Events (Audit Trail)
# ---------------------------------------------------------------------------

class GuardrailEvent(Base, TimestampMixin):
    __tablename__ = "guardrail_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id = Column(String(255), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    guardrail_type = Column(Enum(GuardrailType, native_enum=False, values_callable=lambda e: [m.value for m in e]), nullable=False)
    severity = Column(Enum(GuardrailSeverity, native_enum=False, values_callable=lambda e: [m.value for m in e]), nullable=False)
    trigger_name = Column(String(100), nullable=False)
    triggered = Column(Boolean, nullable=False)
    input_snippet = Column(Text, nullable=True)       # Truncated, no PII
    action_taken = Column(String(100), nullable=True) # "blocked", "warned", "escalated"
    extra_metadata = Column("metadata", JSONB, default=dict)


# ---------------------------------------------------------------------------
# Request Logs (Observability)
# ---------------------------------------------------------------------------

class RequestLog(Base, TimestampMixin):
    __tablename__ = "request_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id = Column(String(255), nullable=False, unique=True, index=True)
    user_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    endpoint = Column(String(255), nullable=False)
    method = Column(String(10), nullable=False)
    status_code = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=True)
    prompt_tokens = Column(Integer, nullable=True)
    completion_tokens = Column(Integer, nullable=True)
    cost_usd = Column(Float, nullable=True)
    error = Column(Text, nullable=True)
    extra_metadata = Column("metadata", JSONB, default=dict)
