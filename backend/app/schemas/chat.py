"""Pydantic v2 schemas for AI Assistant chat routing and RAG grounding."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.services.agents.base import RAGStatusLiteral, RequestedAgentRole


class ChatMessageTurn(BaseModel):
    """Single historical conversation turn passed to the agent orchestrator."""

    role: Literal["user", "assistant", "system"] = "user"
    content: str = Field(min_length=1, max_length=8000)

    @field_validator("content")
    @classmethod
    def _strip_content(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Conversation turn content must not be empty.")
        return stripped


class ChatRequest(BaseModel):
    """Request payload for POST /api/v1/chat."""

    message: str = Field(min_length=1, max_length=8000)
    agent_role: RequestedAgentRole = "auto"
    inspection_id: UUID | None = None
    use_rag: bool = False
    conversation_history: list[ChatMessageTurn] = Field(default_factory=list, max_length=20)

    @field_validator("message")
    @classmethod
    def _strip_message(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("message must not be empty.")
        return stripped


class ChatResponse(BaseModel):
    """Response payload returned by POST /api/v1/chat."""

    reply: str
    agent_used: str
    model: str
    rag_context_used: bool
    rag_status: RAGStatusLiteral
    citations: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    timestamp: datetime
