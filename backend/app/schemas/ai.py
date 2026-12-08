"""Pydantic v2 schemas for AI, CV, logical agent, and RAG capability status."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class GeminiStatusInfo(BaseModel):
    """Gemini LLM configuration and rate-limit status."""

    configured: bool
    model: str
    sdk: Literal["google-genai"] = "google-genai"
    status: Literal["ready", "unconfigured"]
    rate_limit_rpm: int


class CVServiceStatusInfo(BaseModel):
    """Honest status descriptor for each computer vision service interface."""

    name: str
    status: Literal["not_integrated", "operational"]
    ready: bool
    target_stack: str
    message: str
    cv_auto_measure_ready: bool = False


class AgentStatusInfo(BaseModel):
    """Descriptor for each LangGraph-ready logical agent."""

    name: str
    langgraph_ready: bool
    status: str


class RAGStatusInfo(BaseModel):
    """RAG pipeline configuration and pgvector readiness status."""

    status: Literal["architecture_ready", "unconfigured"]
    vector_backend: str
    embeddings_configured: bool
    retriever_configured: bool = False


class AIStatusResponse(BaseModel):
    """Aggregated AI/CV/Agent/RAG capability readout returned by GET /api/v1/ai/status."""

    gemini: GeminiStatusInfo
    cv_services: list[CVServiceStatusInfo]
    agents: list[AgentStatusInfo]
    rag: RAGStatusInfo
