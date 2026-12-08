"""Base abstractions and shared state contract for RoadSight AI logical agents."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any, Literal, TypedDict

AgentRole = Literal["road_inspection", "measurement_estimation", "report_knowledge"]
RequestedAgentRole = Literal[
    "auto", "road_inspection", "measurement_estimation", "report_knowledge"
]
RAGStatusLiteral = Literal["disabled", "unconfigured", "ready"]


class AgentState(TypedDict, total=False):
    """LangGraph-compatible state dictionary passed between logical agents."""

    user_message: str
    requested_role: RequestedAgentRole
    agent_used: str
    inspection_id: str | None
    inspection_context: dict[str, Any]
    image_bytes: bytes | None
    image_mime_type: str | None
    estimation_request: dict[str, Any] | None
    estimation_result: dict[str, Any] | None
    use_rag: bool
    rag_status: RAGStatusLiteral
    rag_context_used: bool
    citations: list[dict[str, Any]]
    conversation_history: list[dict[str, str]]
    response_text: str
    model: str
    warnings: list[str]
    error: str | None


class BaseAgent(ABC):
    """Abstract base class for LangGraph-ready logical agents."""

    name: str
    role: AgentRole
    description: str
    langgraph_ready: bool = True

    def describe(self) -> dict[str, Any]:
        """Return agent capability descriptor for `/api/v1/ai/status`."""
        return {
            "name": self.name,
            "role": self.role,
            "langgraph_ready": self.langgraph_ready,
            "status": "ready",
            "description": self.description,
        }

    @abstractmethod
    def run(self, state: AgentState) -> AgentState:
        """Execute one agent step and return updated AgentState."""

    def to_langgraph_node(self) -> Callable[[AgentState], AgentState]:
        """Return a pure callable node function suitable for LangGraph StateGraph."""

        def _node(state: AgentState) -> AgentState:
            return self.run(state)

        _node.__name__ = f"{self.role}_node"
        return _node
