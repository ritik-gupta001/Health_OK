"""
Health O.K. – Pydantic Schemas (Request / Response)
====================================================
Strict Pydantic v2 schemas for API validation.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator


# ---------------------------------------------------------------------------
# Auth Schemas
# ---------------------------------------------------------------------------

class UserRegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    password: SecretStr = Field(min_length=8)
    full_name: str | None = Field(default=None, max_length=200)

    @field_validator("password", mode="before")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class UserResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    email: str
    username: str
    full_name: str | None
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# Patient Profile Schemas
# ---------------------------------------------------------------------------

class PatientProfileUpdate(BaseModel):
    age: int | None = Field(default=None, ge=0, le=150)
    gender: str | None = Field(default=None, max_length=20)
    blood_type: str | None = Field(default=None, max_length=5)
    height_cm: float | None = Field(default=None, gt=0, lt=300)
    weight_kg: float | None = Field(default=None, gt=0, lt=600)
    allergies: list[str] | None = None
    chronic_conditions: list[str] | None = None
    current_medications: list[str] | None = None
    emergency_contact: dict[str, str] | None = None


class VitalRecordCreate(BaseModel):
    systolic_bp: int | None = Field(default=None, ge=50, le=300)
    diastolic_bp: int | None = Field(default=None, ge=30, le=200)
    heart_rate: int | None = Field(default=None, ge=20, le=300)
    blood_glucose: float | None = Field(default=None, ge=0, le=2000)
    weight_kg: float | None = Field(default=None, gt=0, lt=600)
    temperature_c: float | None = Field(default=None, ge=30, le=45)
    oxygen_saturation: float | None = Field(default=None, ge=0, le=100)


class VitalRecordResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    recorded_at: datetime
    systolic_bp: int | None
    diastolic_bp: int | None
    heart_rate: int | None
    blood_glucose: float | None
    weight_kg: float | None
    temperature_c: float | None
    oxygen_saturation: float | None


# ---------------------------------------------------------------------------
# Chat Schemas
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4096)
    conversation_id: uuid.UUID | None = None
    context: dict[str, Any] | None = None


class ChatSource(BaseModel):
    title: str
    url: str | None = None
    snippet: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)


class GuardrailInfo(BaseModel):
    name: str
    triggered: bool
    severity: str
    action: str | None = None


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    content: str
    role: str = "assistant"
    confidence_score: float | None = None
    sources: list[ChatSource] = []
    guardrails: list[GuardrailInfo] = []
    requires_human_review: bool = False
    is_emergency: bool = False
    disclaimer: str | None = None
    latency_ms: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class ConversationResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    title: str | None
    status: str
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Medical Report Schemas
# ---------------------------------------------------------------------------

class BiomarkerResult(BaseModel):
    name: str
    value: float | str
    unit: str | None = None
    reference_range: str | None = None
    status: str | None = None   # "normal", "high", "low", "critical"
    interpretation: str | None = None


class ReportAnalysisResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    filename: str
    report_type: str | None
    status: str
    ai_summary: str | None
    biomarkers: list[BiomarkerResult] = []
    abnormal_findings: list[str] = []
    recommendations: list[str] = []
    analyzed_at: datetime | None
    created_at: datetime


# ---------------------------------------------------------------------------
# Health Dashboard Schemas
# ---------------------------------------------------------------------------

class HealthScoreResponse(BaseModel):
    overall_score: float = Field(ge=0, le=100)
    bmi: float | None = None
    bmi_category: str | None = None
    bp_status: str | None = None
    glucose_status: str | None = None
    trend: str | None = None     # "improving", "stable", "declining"
    recommendations: list[str] = []


# ---------------------------------------------------------------------------
# Guardrail Event Schema
# ---------------------------------------------------------------------------

class GuardrailEventResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    request_id: str
    guardrail_type: str
    severity: str
    trigger_name: str
    triggered: bool
    action_taken: str | None
    created_at: datetime


# ---------------------------------------------------------------------------
# Generic API Response Wrapper
# ---------------------------------------------------------------------------

class APIResponse(BaseModel):
    success: bool
    message: str
    data: Any | None = None
    request_id: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int
    pages: int
