"""Report & Knowledge Agent for inspection narratives and RAG-grounded spec lookups."""

from __future__ import annotations

from typing import Any

from app.services.agents.base import AgentRole, AgentState, BaseAgent
from app.services.ai.gemini import GeminiService
from app.services.rag.pipeline import RAGPipeline

REPORT_KNOWLEDGE_SYSTEM_PROMPT = (
    "You are RoadSight AI's Report & Knowledge Agent. Draft structured civil "
    "engineering inspection narratives and answer specification questions. Cite only "
    "documents explicitly provided in retrieved context; never fabricate standards, "
    "citations, or numeric repair totals."
)


class ReportKnowledgeAgent(BaseAgent):
    """Prepares inspection narratives and RAG-grounded specification lookups."""

    name: str = "ReportKnowledgeAgent"
    role: AgentRole = "report_knowledge"
    description: str = (
        "Drafts inspection summary narratives and executes RAG-grounded specification "
        "lookups via RAGPipeline + GeminiService."
    )

    def __init__(
        self,
        *,
        rag_pipeline: RAGPipeline | None = None,
        gemini_service: GeminiService | None = None,
    ) -> None:
        self.gemini_service = gemini_service or GeminiService()
        self.rag_pipeline = rag_pipeline or RAGPipeline(gemini_service=self.gemini_service)

    def run(self, state: AgentState) -> AgentState:
        updated: AgentState = dict(state)
        warnings = list(updated.get("warnings") or [])
        user_message = (updated.get("user_message") or "").strip()
        if not user_message:
            raise ValueError("user_message must not be empty for ReportKnowledgeAgent.")

        use_rag = bool(updated.get("use_rag", False))
        inspection_ctx: dict[str, Any] = dict(updated.get("inspection_context") or {})
        context_lines = [
            f"- {k}: {v}" for k, v in inspection_ctx.items() if v is not None and v != ""
        ]
        prompt = user_message
        if context_lines:
            prompt = (
                "Inspection / Report Context:\n"
                + "\n".join(context_lines)
                + f"\n\nRequest: {user_message}"
            )

        if use_rag:
            rag_result = self.rag_pipeline.retrieve_and_answer(
                prompt,
                system_instruction=REPORT_KNOWLEDGE_SYSTEM_PROMPT,
            )
            warnings.extend(rag_result.warnings)
            updated["agent_used"] = self.name
            updated["response_text"] = rag_result.answer
            updated["model"] = rag_result.model
            updated["rag_context_used"] = rag_result.rag_context_used
            updated["rag_status"] = rag_result.rag_status
            updated["citations"] = [c.model_dump() for c in rag_result.citations]
            updated["warnings"] = warnings
            return updated

        llm_result = self.gemini_service.generate_text(
            prompt,
            system_instruction=REPORT_KNOWLEDGE_SYSTEM_PROMPT,
            conversation_history=updated.get("conversation_history"),
        )
        updated["agent_used"] = self.name
        updated["response_text"] = llm_result.text
        updated["model"] = llm_result.model
        updated["rag_context_used"] = False
        updated["rag_status"] = "disabled"
        updated["citations"] = []
        updated["warnings"] = warnings
        return updated
