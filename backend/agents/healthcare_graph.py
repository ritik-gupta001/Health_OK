"""
Health O.K. – LangGraph Agent Workflow
=========================================
Multi-agent pipeline using LangGraph's StateGraph.

Agents:
  1. Safety Agent       — runs guardrails first
  2. Memory Agent       — injects patient context
  3. RAG Agent          — retrieves medical knowledge
  4. Medical Agent      — generates response using LLM
  5. Output Validator   — checks response quality
  6. Emergency Agent    — handles crisis escalation

State Machine Transitions:
  START → safety → memory → rag → medical_agent → output_validator → END
                ↓ (blocked)              ↓ (emergency)
              END                   emergency_handler → END
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from backend.config.settings import get_settings
from backend.core.logging import get_logger
from backend.guardrails.engine import GuardrailEngine, GuardrailReport, get_guardrail_engine
from backend.prompts.templates import (
    EMERGENCY_SYSTEM_PROMPT,
    MEDICAL_SYSTEM_PROMPT,
    build_system_prompt,
)
from backend.rag.pipeline import RAGService, RetrievedChunk, get_rag_service

logger = get_logger(__name__)
settings = get_settings()


# ---------------------------------------------------------------------------
# LangGraph State
# ---------------------------------------------------------------------------

class AgentState(TypedDict):
    """Shared state object passed between all nodes in the graph."""
    # Core conversation
    messages: Annotated[list, add_messages]
    user_id: str
    conversation_id: str
    request_id: str

    # Guardrail results
    input_guardrail_report: GuardrailReport | None
    output_guardrail_report: GuardrailReport | None
    blocked: bool
    is_emergency: bool
    requires_human_review: bool

    # RAG results
    retrieved_chunks: list[RetrievedChunk]
    rag_context: str

    # Patient memory context
    patient_context: dict[str, Any]

    # Response metadata
    confidence_score: float
    latency_ms: int | None
    prompt_tokens: int | None
    completion_tokens: int | None
    cost_usd: float | None
    final_response: str | None
    sources: list[dict]
    error: str | None


def _initial_state() -> AgentState:
    """Returns a zeroed-out initial state."""
    return AgentState(
        messages=[],
        user_id="",
        conversation_id="",
        request_id=str(uuid.uuid4()),
        input_guardrail_report=None,
        output_guardrail_report=None,
        blocked=False,
        is_emergency=False,
        requires_human_review=False,
        retrieved_chunks=[],
        rag_context="",
        patient_context={},
        confidence_score=1.0,
        latency_ms=None,
        prompt_tokens=None,
        completion_tokens=None,
        cost_usd=None,
        final_response=None,
        sources=[],
        error=None,
    )


# ---------------------------------------------------------------------------
# Node Implementations
# ---------------------------------------------------------------------------

class SafetyAgentNode:
    """Node 1: Run all input guardrails before any LLM call."""

    def __init__(self, engine: GuardrailEngine) -> None:
        self._engine = engine

    def __call__(self, state: AgentState) -> dict:
        last_human = next(
            (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)),
            None,
        )
        if not last_human:
            return {"blocked": True, "error": "No human message found"}

        report = self._engine.check_input(
            last_human.content,
            context={"user_id": state["user_id"]},
        )

        logger.info(
            "safety_agent_complete",
            blocked=report.blocked,
            is_emergency=report.is_emergency,
            triggers=[r.name for r in report.triggered_guardrails],
        )

        updates: dict = {
            "input_guardrail_report": report,
            "blocked": report.blocked,
            "is_emergency": report.is_emergency,
            "requires_human_review": report.requires_human_review,
        }

        # If PII was redacted, replace the message content
        if report.modified_input and not report.blocked:
            clean_messages = list(state["messages"])
            for i, msg in enumerate(clean_messages):
                if isinstance(msg, HumanMessage) and msg.content == last_human.content:
                    clean_messages[i] = HumanMessage(content=report.modified_input)
                    break
            updates["messages"] = clean_messages

        # If blocked, set a final response immediately
        if report.blocked:
            blocked_result = next(
                (r for r in report.triggered_guardrails if r.triggered and r.modified_content),
                None,
            )
            msg = (
                blocked_result.modified_content
                if blocked_result
                else "I'm unable to assist with that request. Please ask a medical question."
            )
            updates["final_response"] = msg
            updates["messages"] = [*state["messages"], AIMessage(content=msg)]

        return updates


class MemoryAgentNode:
    """Node 2: Inject patient context (allergies, conditions, medications)."""

    def __call__(self, state: AgentState) -> dict:
        if not state["user_id"]:
            return {"patient_context": {}}

        # In production: fetch from PatientProfile repository
        # Here we return whatever was pre-loaded into state
        logger.info("memory_agent_injected", user_id=state["user_id"])
        return {}


class RAGAgentNode:
    """Node 3: Retrieve relevant medical knowledge."""

    def __init__(self, rag_service: RAGService) -> None:
        self._rag = rag_service

    async def __call__(self, state: AgentState) -> dict:
        last_human = next(
            (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)),
            None,
        )
        if not last_human:
            return {"rag_context": "", "retrieved_chunks": []}

        import asyncio
        context, chunks = await self._rag.retrieve_context(last_human.content)

        logger.info("rag_agent_complete", chunks_retrieved=len(chunks))
        sources = [
            {"title": c.source, "snippet": c.content[:200], "confidence": c.score}
            for c in chunks
        ]
        return {
            "rag_context": context,
            "retrieved_chunks": chunks,
            "sources": sources,
        }


class MedicalAgentNode:
    """Node 4: Generate the medical response using the LLM."""

    def __init__(self) -> None:
        self._llm = ChatOpenAI(
            model=settings.llm.primary_model,
            temperature=settings.llm.temperature,
            max_tokens=settings.llm.max_tokens,
            api_key=settings.llm.openai_api_key.get_secret_value(),
        )

    async def __call__(self, state: AgentState) -> dict:
        import time

        patient_ctx = state.get("patient_context", {})
        rag_context = state.get("rag_context", "")

        system_prompt = build_system_prompt(
            patient_context=patient_ctx,
            rag_context=rag_context,
        )

        messages = [SystemMessage(content=system_prompt)] + state["messages"]

        start_ms = time.monotonic()
        try:
            response = await self._llm.ainvoke(messages)
            elapsed_ms = int((time.monotonic() - start_ms) * 1000)

            prompt_tokens = response.usage_metadata.get("input_tokens") if response.usage_metadata else None
            completion_tokens = response.usage_metadata.get("output_tokens") if response.usage_metadata else None

            # Rough cost estimate (gpt-4o-mini pricing)
            cost = None
            if prompt_tokens and completion_tokens:
                cost = (prompt_tokens * 0.00000015) + (completion_tokens * 0.0000006)

            logger.info(
                "medical_agent_response",
                latency_ms=elapsed_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                cost_usd=cost,
            )

            return {
                "messages": [response],
                "final_response": response.content,
                "latency_ms": elapsed_ms,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cost_usd": cost,
            }

        except Exception as exc:
            logger.error("medical_agent_error", error=str(exc))
            fallback = (
                "I experienced a technical issue. Please try again, "
                "or consult a healthcare professional directly."
            )
            return {
                "messages": [AIMessage(content=fallback)],
                "final_response": fallback,
                "error": str(exc),
            }


class OutputValidatorNode:
    """Node 5: Run output guardrails on the LLM's response."""

    def __init__(self, engine: GuardrailEngine) -> None:
        self._engine = engine

    def __call__(self, state: AgentState) -> dict:
        raw_response = state.get("final_response", "")
        if not raw_response:
            return {}

        report = self._engine.check_output(raw_response)
        # If the output was modified (e.g. disclaimer added), update the response
        final = report.output_text or raw_response

        # Compute a simple confidence score from guardrail triggers
        triggered_count = len(report.triggered_guardrails)
        confidence = max(0.5, 1.0 - (triggered_count * 0.1))

        return {
            "output_guardrail_report": report,
            "final_response": final,
            "confidence_score": confidence,
        }


class EmergencyHandlerNode:
    """Node 6: Handle emergency/crisis situations."""

    def __call__(self, state: AgentState) -> dict:
        report = state.get("input_guardrail_report")
        crisis_result = next(
            (r for r in (report.results if report else []) if r.modified_content),
            None,
        )
        msg = crisis_result.modified_content if crisis_result else (
            "This appears to be an urgent situation. "
            "Please call emergency services (112/911) immediately. "
            "I am alerting our medical support team."
        )
        logger.critical(
            "emergency_escalated",
            user_id=state["user_id"],
            request_id=state["request_id"],
        )
        return {
            "final_response": msg,
            "messages": [AIMessage(content=msg)],
            "requires_human_review": True,
        }


# ---------------------------------------------------------------------------
# Routing Functions
# ---------------------------------------------------------------------------

def route_after_safety(state: AgentState) -> str:
    if state["blocked"]:
        return "blocked_response"
    if state["is_emergency"]:
        return "emergency_handler"
    return "memory_agent"


def route_after_output_validator(state: AgentState) -> str:
    if state["requires_human_review"]:
        return "human_review_queue"
    return END


# ---------------------------------------------------------------------------
# Graph Builder
# ---------------------------------------------------------------------------

class HealthcareAgentGraph:
    """
    Assembles and compiles the LangGraph agent state machine.
    Dependency injection via constructor parameters.
    """

    def __init__(
        self,
        guardrail_engine: GuardrailEngine | None = None,
        rag_service: RAGService | None = None,
    ) -> None:
        self._engine = guardrail_engine or get_guardrail_engine()
        self._rag = rag_service or get_rag_service()

    def build(self):
        """Build and compile the state graph. Returns a compiled runnable."""
        builder = StateGraph(AgentState)

        # Register nodes
        builder.add_node("safety_agent", SafetyAgentNode(self._engine))
        builder.add_node("memory_agent", MemoryAgentNode())
        builder.add_node("rag_agent", RAGAgentNode(self._rag))
        builder.add_node("medical_agent", MedicalAgentNode())
        builder.add_node("output_validator", OutputValidatorNode(self._engine))
        builder.add_node("emergency_handler", EmergencyHandlerNode())
        builder.add_node("blocked_response", lambda s: {})   # No-op; state already set
        builder.add_node("human_review_queue", lambda s: {}) # In prod: send to HITL queue

        # Define edges
        builder.add_edge(START, "safety_agent")
        builder.add_conditional_edges("safety_agent", route_after_safety, {
            "blocked_response": "blocked_response",
            "emergency_handler": "emergency_handler",
            "memory_agent": "memory_agent",
        })
        builder.add_edge("memory_agent", "rag_agent")
        builder.add_edge("rag_agent", "medical_agent")
        builder.add_edge("medical_agent", "output_validator")
        builder.add_conditional_edges("output_validator", route_after_output_validator, {
            "human_review_queue": "human_review_queue",
            END: END,
        })
        builder.add_edge("emergency_handler", END)
        builder.add_edge("blocked_response", END)
        builder.add_edge("human_review_queue", END)

        return builder.compile()


# Singleton compiled graph
_compiled_graph = None


def get_agent_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = HealthcareAgentGraph().build()
    return _compiled_graph
