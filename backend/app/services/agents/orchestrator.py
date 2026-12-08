"""Deterministic keyword/intent orchestrator routing between the 3 logical agents."""

from __future__ import annotations

import re
from typing import Any

from app.services.agents.base import AgentRole, AgentState, BaseAgent, RequestedAgentRole
from app.services.agents.measurement_estimation import MeasurementEstimationAgent
from app.services.agents.report_knowledge import ReportKnowledgeAgent
from app.services.agents.road_inspection import RoadInspectionAgent
from app.services.ai.gemini import GeminiService
from app.services.estimation.engine import MaterialEstimationEngine
from app.services.rag.pipeline import RAGPipeline

MEASUREMENT_KEYWORDS: tuple[str, ...] = (
    "estimate",
    "estimates",
    "estimation",
    "material",
    "materials",
    "asphalt",
    "concrete",
    "bitumen",
    "tack coat",
    "density",
    "volume",
    "mass",
    "tonnage",
    "cost",
    "costs",
    "price",
    "prices",
    "compaction",
    "wastage",
    "dimension",
    "dimensions",
    "depth",
    "width",
    "length",
    "gsd",
)

REPORT_KNOWLEDGE_KEYWORDS: tuple[str, ...] = (
    "report",
    "reports",
    "summary",
    "summaries",
    "narrative",
    "specification",
    "specifications",
    "spec",
    "specs",
    "standard",
    "standards",
    "manual",
    "manuals",
    "policy",
    "policies",
    "guideline",
    "guidelines",
    "aashto",
    "astm",
    "irc",
    "rag",
    "document",
    "documents",
    "citation",
    "citations",
    "export",
)

_MEASUREMENT_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(kw) for kw in MEASUREMENT_KEYWORDS) + r")\b",
    re.IGNORECASE,
)
_REPORT_KNOWLEDGE_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(kw) for kw in REPORT_KNOWLEDGE_KEYWORDS) + r")\b",
    re.IGNORECASE,
)


class AgentOrchestrator:
    """Routes chat/workflow state to the appropriate RoadSight AI logical agent."""

    def __init__(
        self,
        *,
        gemini_service: GeminiService | None = None,
        estimation_engine: MaterialEstimationEngine | None = None,
        rag_pipeline: RAGPipeline | None = None,
    ) -> None:
        self.gemini_service = gemini_service or GeminiService()
        self.estimation_engine = estimation_engine or MaterialEstimationEngine()
        self.rag_pipeline = rag_pipeline or RAGPipeline(gemini_service=self.gemini_service)

        self.road_inspection_agent = RoadInspectionAgent(gemini_service=self.gemini_service)
        self.measurement_estimation_agent = MeasurementEstimationAgent(
            estimation_engine=self.estimation_engine,
            gemini_service=self.gemini_service,
        )
        self.report_knowledge_agent = ReportKnowledgeAgent(
            rag_pipeline=self.rag_pipeline,
            gemini_service=self.gemini_service,
        )

        self._agents: dict[AgentRole, BaseAgent] = {
            "road_inspection": self.road_inspection_agent,
            "measurement_estimation": self.measurement_estimation_agent,
            "report_knowledge": self.report_knowledge_agent,
        }

    def route_role(
        self,
        message: str,
        requested_role: RequestedAgentRole = "auto",
        *,
        has_estimation_request: bool = False,
        use_rag: bool = False,
    ) -> AgentRole:
        """Select a concrete agent role from an explicit role or deterministic intent keywords."""
        if requested_role != "auto":
            if requested_role in self._agents:
                return requested_role
            raise ValueError(f"Unsupported agent role: {requested_role}")

        if has_estimation_request:
            return "measurement_estimation"
        if use_rag:
            return "report_knowledge"

        measurement_hits = len(_MEASUREMENT_PATTERN.findall(message))
        report_hits = len(_REPORT_KNOWLEDGE_PATTERN.findall(message))
        if measurement_hits == 0 and report_hits == 0:
            return "road_inspection"
        if report_hits > measurement_hits:
            return "report_knowledge"
        return "measurement_estimation"

    def get_agent(self, role: AgentRole) -> BaseAgent:
        """Return the logical agent instance for a concrete role."""
        return self._agents[role]

    def run(self, state: AgentState) -> AgentState:
        """Route and execute the selected agent on the provided AgentState."""
        requested_role: RequestedAgentRole = state.get("requested_role", "auto")
        message = state.get("user_message", "")
        role = self.route_role(
            message,
            requested_role,
            has_estimation_request=state.get("estimation_request") is not None,
            use_rag=bool(state.get("use_rag", False)),
        )
        agent = self._agents[role]
        return agent.run(state)

    def describe_agents(self) -> list[dict[str, Any]]:
        """Return status descriptors for all 3 logical agents for `/api/v1/ai/status`."""
        return [
            {
                "name": agent.name,
                "langgraph_ready": agent.langgraph_ready,
                "status": "ready" if self.gemini_service.is_configured() else "awaiting_gemini_key",
            }
            for agent in self._agents.values()
        ]
