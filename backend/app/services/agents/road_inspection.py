"""Road Inspection Agent coordinating inspection intake and visual summaries."""

from __future__ import annotations

from typing import Any

from app.services.agents.base import AgentRole, AgentState, BaseAgent
from app.services.ai.gemini import GeminiService, GeminiTextResult

ROAD_INSPECTION_SYSTEM_PROMPT = (
    "You are RoadSight AI's Road Inspection Agent. Assist civil engineers with road "
    "surface damage triage, pothole severity assessment, safety prioritization, and "
    "inspection intake workflows. Never fabricate GPS coordinates, camera calibration "
    "data, or quantitative measurements that were not provided."
)


class RoadInspectionAgent(BaseAgent):
    """Coordinates inspection intake, image metadata checks, and visual summary."""

    name: str = "RoadInspectionAgent"
    role: AgentRole = "road_inspection"
    description: str = (
        "Coordinates inspection intake, image metadata verification, and visual "
        "damage summaries via Gemini when configured."
    )

    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        self.gemini_service = gemini_service or GeminiService()

    def run(self, state: AgentState) -> AgentState:
        updated: AgentState = dict(state)
        warnings = list(updated.get("warnings") or [])
        user_message = (updated.get("user_message") or "").strip()
        if not user_message:
            raise ValueError("user_message must not be empty for RoadInspectionAgent.")

        inspection_ctx: dict[str, Any] = dict(updated.get("inspection_context") or {})
        inspection_id = updated.get("inspection_id")
        if inspection_id and "inspection_id" not in inspection_ctx:
            inspection_ctx["inspection_id"] = inspection_id

        warnings.append(
            "Automated CV detection/segmentation models are not_integrated; "
            "no synthetic bounding boxes or depth maps were generated."
        )

        image_bytes = updated.get("image_bytes")
        image_mime = updated.get("image_mime_type")

        context_lines = [
            f"{k}: {v}" for k, v in inspection_ctx.items() if v is not None and v != ""
        ]
        enriched_prompt = user_message
        if context_lines:
            enriched_prompt = (
                "Inspection Metadata Context:\n"
                + "\n".join(f"- {line}" for line in context_lines)
                + f"\n\nEngineer Request: {user_message}"
            )

        if image_bytes and image_mime:
            result = self.gemini_service.analyze_image(
                image_bytes,
                image_mime,
                enriched_prompt,
                system_instruction=ROAD_INSPECTION_SYSTEM_PROMPT,
            )
            assert isinstance(result, GeminiTextResult)
        else:
            result = self.gemini_service.generate_text(
                enriched_prompt,
                system_instruction=ROAD_INSPECTION_SYSTEM_PROMPT,
                conversation_history=updated.get("conversation_history"),
            )

        updated["agent_used"] = self.name
        updated["response_text"] = result.text
        updated["model"] = result.model
        updated["rag_context_used"] = False
        updated["rag_status"] = "disabled"
        updated["citations"] = []
        updated["warnings"] = warnings
        return updated
