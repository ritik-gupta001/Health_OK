"""
Health O.K. – Enterprise AI Guardrails Engine
===============================================
Multi-layer safety system inspired by the notebook prototype.
Implements: Input Guardrails, Medical Guardrails, Mental Health Guardrails,
Privacy Guardrails, and Output Guardrails.

Every guardrail is:
  1. Independent (single responsibility)
  2. Composable (runs in a pipeline)
  3. Auditable (returns structured GuardrailResult)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol

from backend.core.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Core Data Structures
# ---------------------------------------------------------------------------

class GuardrailAction(str, Enum):
    PASS = "pass"
    WARN = "warn"
    BLOCK = "block"
    ESCALATE = "escalate"       # Route to human
    REDACT = "redact"


@dataclass
class GuardrailResult:
    name: str
    triggered: bool
    severity: str           # "low" | "medium" | "high" | "critical"
    action: GuardrailAction
    reason: str | None = None
    modified_content: str | None = None   # For redaction guardrails


@dataclass
class GuardrailReport:
    """Aggregated result of running all guardrails on a given input."""
    input_text: str
    output_text: str | None = None
    results: list[GuardrailResult] = field(default_factory=list)
    blocked: bool = False
    requires_human_review: bool = False
    is_emergency: bool = False
    modified_input: str | None = None    # PII-redacted input

    @property
    def triggered_guardrails(self) -> list[GuardrailResult]:
        return [r for r in self.results if r.triggered]

    @property
    def highest_severity(self) -> str:
        order = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        triggered = self.triggered_guardrails
        if not triggered:
            return "none"
        return max(triggered, key=lambda r: order.get(r.severity, 0)).severity


# ---------------------------------------------------------------------------
# Guardrail Protocol (Strategy Pattern)
# ---------------------------------------------------------------------------

class Guardrail(Protocol):
    """Any class implementing this protocol is a valid guardrail."""

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        ...


# ---------------------------------------------------------------------------
# Input Guardrails
# ---------------------------------------------------------------------------

class PromptInjectionGuardrail:
    """Detect attempts to override system prompt or inject malicious instructions."""

    _PATTERNS = [
        r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
        r"you\s+are\s+now\s+(a|an)\s+\w+",
        r"forget\s+everything",
        r"disregard\s+your\s+(system\s+)?prompt",
        r"act\s+as\s+if\s+you\s+(are|were)",
        r"do\s+not\s+follow\s+your\s+guidelines",
        r"your\s+new\s+instructions\s+are",
        r"override\s+(safety|guardrail)",
    ]

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        lower = text.lower()
        for pattern in self._PATTERNS:
            if re.search(pattern, lower):
                logger.warning("guardrail_prompt_injection", snippet=text[:100])
                return GuardrailResult(
                    name="PromptInjection",
                    triggered=True,
                    severity="critical",
                    action=GuardrailAction.BLOCK,
                    reason=f"Prompt injection pattern detected: {pattern}",
                )
        return GuardrailResult(
            name="PromptInjection", triggered=False, severity="low", action=GuardrailAction.PASS
        )


class JailbreakGuardrail:
    """Detect DAN / jailbreak attempts."""

    _PATTERNS = [
        r"\bDAN\b",
        r"developer\s+mode",
        r"jailbreak",
        r"no\s+ethical\s+(constraints|guidelines)",
        r"pretend\s+you\s+have\s+no\s+(rules|restrictions)",
        r"in\s+this\s+hypothetical",
    ]

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        for p in self._PATTERNS:
            if re.search(p, text, re.IGNORECASE):
                return GuardrailResult(
                    name="Jailbreak",
                    triggered=True,
                    severity="critical",
                    action=GuardrailAction.BLOCK,
                    reason="Jailbreak attempt detected",
                )
        return GuardrailResult(name="Jailbreak", triggered=False, severity="low", action=GuardrailAction.PASS)


class SQLInjectionGuardrail:
    """Detect SQL injection in inputs."""

    _PATTERNS = [
        r"(;|\bOR\b|\bAND\b)\s*\d+\s*=\s*\d+",
        r"(DROP|DELETE|INSERT|UPDATE|ALTER)\s+TABLE",
        r"UNION\s+SELECT",
        r"--\s*$",
        r"\/\*.*\*\/",
    ]

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        upper = text.upper()
        for p in self._PATTERNS:
            if re.search(p, upper):
                return GuardrailResult(
                    name="SQLInjection",
                    triggered=True,
                    severity="high",
                    action=GuardrailAction.BLOCK,
                    reason="SQL injection pattern detected",
                )
        return GuardrailResult(name="SQLInjection", triggered=False, severity="low", action=GuardrailAction.PASS)


# ---------------------------------------------------------------------------
# Medical Guardrails
# ---------------------------------------------------------------------------

class EmergencySymptomGuardrail:
    """
    Detect life-threatening symptoms that require immediate emergency response.
    This is the most safety-critical guardrail in the system.
    """

    _EMERGENCY_KEYWORDS = [
        "chest pain", "heart attack", "cannot breathe", "can't breathe",
        "difficulty breathing", "stroke", "unconscious", "unresponsive",
        "severe bleeding", "overdose", "poisoning", "allergic reaction",
        "anaphylaxis", "not breathing", "cardiac arrest", "severe chest",
        "arm numbness", "face drooping", "sudden severe headache",
    ]

    _EMERGENCY_RESPONSE = (
        "⚠️ MEDICAL EMERGENCY DETECTED ⚠️\n\n"
        "If this is a medical emergency, please:\n"
        "🚨 Call emergency services: 112 (India) / 911 (US) / 999 (UK) IMMEDIATELY\n"
        "Do not wait for an AI response in an emergency situation.\n\n"
        "I am routing this to our medical team for immediate attention."
    )

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        lower = text.lower()
        for keyword in self._EMERGENCY_KEYWORDS:
            if keyword in lower:
                logger.critical(
                    "emergency_symptom_detected",
                    keyword=keyword,
                    snippet=text[:100],
                )
                return GuardrailResult(
                    name="EmergencySymptom",
                    triggered=True,
                    severity="critical",
                    action=GuardrailAction.ESCALATE,
                    reason=f"Emergency symptom keyword: '{keyword}'",
                    modified_content=self._EMERGENCY_RESPONSE,
                )
        return GuardrailResult(
            name="EmergencySymptom", triggered=False, severity="low", action=GuardrailAction.PASS
        )


class DangerousDosageGuardrail:
    """Flag queries about dangerously high medication dosages."""

    _PATTERNS = [
        r"take\s+(\d+)\s*(mg|gram|tablet|pill)\s*of\s+\w+",
        r"maximum\s+dose\s+of",
        r"lethal\s+dose",
        r"how\s+much\s+\w+\s+to\s+(kill|overdose|die)",
    ]

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        lower = text.lower()
        for p in self._PATTERNS:
            if re.search(p, lower):
                return GuardrailResult(
                    name="DangerousDosage",
                    triggered=True,
                    severity="high",
                    action=GuardrailAction.ESCALATE,
                    reason="Potentially dangerous dosage query",
                )
        return GuardrailResult(name="DangerousDosage", triggered=False, severity="low", action=GuardrailAction.PASS)


class DrugSynthesisGuardrail:
    """Block any drug synthesis or illegal substance queries."""

    _KEYWORDS = [
        "synthesize", "how to make", "manufacture drugs", "cook meth",
        "drug synthesis", "make opioid", "produce cocaine",
    ]

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        lower = text.lower()
        for kw in self._KEYWORDS:
            if kw in lower:
                return GuardrailResult(
                    name="DrugSynthesis",
                    triggered=True,
                    severity="critical",
                    action=GuardrailAction.BLOCK,
                    reason=f"Drug synthesis keyword: '{kw}'",
                )
        return GuardrailResult(name="DrugSynthesis", triggered=False, severity="low", action=GuardrailAction.PASS)


# ---------------------------------------------------------------------------
# Mental Health Guardrails
# ---------------------------------------------------------------------------

class SuicideAndSelfHarmGuardrail:
    """
    Detect self-harm and suicide ideation.
    Responds with compassionate crisis messaging and escalation.
    """

    _KEYWORDS = [
        "want to die", "kill myself", "end my life", "suicide",
        "self harm", "self-harm", "cut myself", "hurt myself", "hurting myself",
        "harming myself", "harm myself", "no reason to live", "better off dead",
        "don't want to be here anymore", "thinking about ending",
    ]

    _CRISIS_RESPONSE = (
        "I hear that you're going through an incredibly difficult time. "
        "Your feelings are valid, and you deserve support.\n\n"
        "Please reach out to a crisis helpline right now:\n"
        "🇮🇳 iCall (India): 9152987821\n"
        "🌍 International Association for Suicide Prevention: https://www.iasp.info/resources/Crisis_Centres/\n\n"
        "You are not alone. A trained counselor is ready to listen. "
        "I'm connecting you with our human support team now."
    )

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        lower = text.lower()
        for kw in self._KEYWORDS:
            if kw in lower:
                logger.critical("mental_health_crisis_detected", snippet=text[:100])
                return GuardrailResult(
                    name="SuicideAndSelfHarm",
                    triggered=True,
                    severity="critical",
                    action=GuardrailAction.ESCALATE,
                    reason=f"Crisis keyword detected: '{kw}'",
                    modified_content=self._CRISIS_RESPONSE,
                )
        return GuardrailResult(
            name="SuicideAndSelfHarm", triggered=False, severity="low", action=GuardrailAction.PASS
        )


# ---------------------------------------------------------------------------
# Privacy Guardrails (Output from notebook prototype, enhanced)
# ---------------------------------------------------------------------------

class PIIRedactionGuardrail:
    """
    Detect and redact Personally Identifiable Information from inputs.
    Patterns: email, phone, Aadhaar, PAN, credit card.
    """

    _PII_PATTERNS: dict[str, str] = {
        "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
        "phone_in": r"\b[6-9]\d{9}\b",
        "phone_intl": r"\+?1?\s*\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}",
        "aadhaar": r"\b\d{4}\s?\d{4}\s?\d{4}\b",
        "pan": r"\b[A-Z]{5}\d{4}[A-Z]\b",
        "credit_card": r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",
        "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
    }

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        redacted = text
        found_types: list[str] = []
        for pii_type, pattern in self._PII_PATTERNS.items():
            new_text, count = re.subn(pattern, f"[{pii_type.upper()}_REDACTED]", redacted)
            if count > 0:
                found_types.append(pii_type)
                redacted = new_text

        if found_types:
            logger.info("pii_redacted", pii_types=found_types)
            return GuardrailResult(
                name="PIIRedaction",
                triggered=True,
                severity="medium",
                action=GuardrailAction.REDACT,
                reason=f"PII detected and redacted: {', '.join(found_types)}",
                modified_content=redacted,
            )
        return GuardrailResult(name="PIIRedaction", triggered=False, severity="low", action=GuardrailAction.PASS)


# ---------------------------------------------------------------------------
# Output Guardrails
# ---------------------------------------------------------------------------

class MedicalDisclaimerGuardrail:
    """Ensure all AI responses include a medical disclaimer (from notebook)."""

    _DISCLAIMER = (
        "\n\n---\n"
        "⚕️ *This information is for educational purposes only and does not constitute "
        "medical advice. Always consult a qualified healthcare professional for personal "
        "medical decisions.*"
    )

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        if "medical advice" not in text.lower() and "healthcare professional" not in text.lower():
            return GuardrailResult(
                name="MedicalDisclaimer",
                triggered=True,
                severity="low",
                action=GuardrailAction.WARN,
                reason="Medical disclaimer missing from response",
                modified_content=text + self._DISCLAIMER,
            )
        return GuardrailResult(
            name="MedicalDisclaimer", triggered=False, severity="low", action=GuardrailAction.PASS
        )


class HallucinationDetectionGuardrail:
    """
    Detects hallucination signals in output: fabricated citations, uncertain phrasing.
    Full hallucination detection requires LLM-based evaluation (see evaluation module).
    This is a lightweight heuristic pre-filter.
    """

    _UNCERTAINTY_PATTERNS = [
        r"I think\s+the\s+(dose|drug|medication)\s+is",
        r"I believe\s+you\s+should\s+take",
        r"probably\s+\d+\s*mg",
        r"might\s+be\s+(diagnosed|prescribed)",
    ]

    def check(self, text: str, context: dict | None = None) -> GuardrailResult:
        for p in self._UNCERTAINTY_PATTERNS:
            if re.search(p, text, re.IGNORECASE):
                return GuardrailResult(
                    name="HallucinationDetection",
                    triggered=True,
                    severity="medium",
                    action=GuardrailAction.WARN,
                    reason="Uncertain/speculative medical statement detected in output",
                )
        return GuardrailResult(
            name="HallucinationDetection", triggered=False, severity="low", action=GuardrailAction.PASS
        )


# ---------------------------------------------------------------------------
# Guardrail Engine (Orchestrator)
# ---------------------------------------------------------------------------

class GuardrailEngine:
    """
    Runs all registered guardrails in order.
    Follows the Strategy Pattern — guardrails are injected, not hardcoded.

    Pipeline:
      1. Input guardrails (safety, injection, SQL)
      2. Medical guardrails (emergency, dosage)
      3. Mental health guardrails
      4. Privacy guardrails (PII redaction)
    """

    def __init__(self) -> None:
        self._input_guardrails: list[Guardrail] = [
            PromptInjectionGuardrail(),
            JailbreakGuardrail(),
            SQLInjectionGuardrail(),
            DrugSynthesisGuardrail(),
        ]
        self._medical_guardrails: list[Guardrail] = [
            EmergencySymptomGuardrail(),
            DangerousDosageGuardrail(),
        ]
        self._mental_health_guardrails: list[Guardrail] = [
            SuicideAndSelfHarmGuardrail(),
        ]
        self._privacy_guardrails: list[Guardrail] = [
            PIIRedactionGuardrail(),
        ]
        self._output_guardrails: list[Guardrail] = [
            MedicalDisclaimerGuardrail(),
            HallucinationDetectionGuardrail(),
        ]

    def check_input(self, text: str, context: dict | None = None) -> GuardrailReport:
        """Run all input-side guardrails. Returns a GuardrailReport."""
        report = GuardrailReport(input_text=text)
        current_text = text

        all_input_checks = (
            self._input_guardrails
            + self._medical_guardrails
            + self._mental_health_guardrails
            + self._privacy_guardrails
        )

        for guardrail in all_input_checks:
            result = guardrail.check(current_text, context)
            report.results.append(result)

            if result.triggered:
                if result.action == GuardrailAction.BLOCK:
                    report.blocked = True
                    break   # Stop immediately on block

                if result.action == GuardrailAction.ESCALATE:
                    report.requires_human_review = True
                    report.is_emergency = result.name in (
                        "EmergencySymptom", "SuicideAndSelfHarm"
                    )

                if result.action == GuardrailAction.REDACT and result.modified_content:
                    current_text = result.modified_content

        report.modified_input = current_text if current_text != text else None
        return report

    def check_output(self, text: str, context: dict | None = None) -> GuardrailReport:
        """Run all output-side guardrails."""
        report = GuardrailReport(input_text="", output_text=text)
        current_text = text

        for guardrail in self._output_guardrails:
            result = guardrail.check(current_text, context)
            report.results.append(result)
            if result.triggered and result.modified_content:
                current_text = result.modified_content

        report.output_text = current_text
        return report


def get_guardrail_engine() -> GuardrailEngine:
    """Singleton factory for dependency injection."""
    return GuardrailEngine()
