"""Measurement & Estimation Agent invoking the deterministic Python engine."""

from __future__ import annotations

from typing import Any

from app.services.agents.base import AgentRole, AgentState, BaseAgent
from app.services.ai.gemini import GeminiService
from app.services.estimation.engine import EstimationRequest, MaterialEstimationEngine

MEASUREMENT_SYSTEM_PROMPT = (
    "You are RoadSight AI's Measurement & Estimation Agent. Explain road repair "
    "measurement verification (estimated vs physically_verified), unit conversions, "
    "and deterministic volume/mass/cost formulas. NEVER invent pothole dimensions, "
    "material densities, or repair costs; direct quantitative calculations to the "
    "deterministic estimation engine."
)


class MeasurementEstimationAgent(BaseAgent):
    """Validates dimensions/calibration and invokes MaterialEstimationEngine deterministically."""

    name: str = "MeasurementEstimationAgent"
    role: AgentRole = "measurement_estimation"
    description: str = (
        "Validates dimensions and calibration status, and executes deterministic "
        "material quantity and cost calculations without LLM arithmetic."
    )

    def __init__(
        self,
        *,
        estimation_engine: MaterialEstimationEngine | None = None,
        gemini_service: GeminiService | None = None,
    ) -> None:
        self.estimation_engine = estimation_engine or MaterialEstimationEngine()
        self.gemini_service = gemini_service or GeminiService()

    def run(self, state: AgentState) -> AgentState:
        updated: AgentState = dict(state)
        warnings = list(updated.get("warnings") or [])
        raw_est_req = updated.get("estimation_request")

        if raw_est_req is not None:
            request = (
                raw_est_req
                if isinstance(raw_est_req, EstimationRequest)
                else EstimationRequest.model_validate(raw_est_req)
            )
            result = self.estimation_engine.calculate(request)
            if result.measurement_verification_status == "estimated":
                warnings.append(
                    "Measurement verification status is 'estimated' (not physically_verified)."
                )

            summary = (
                f"Deterministic estimate for {result.material_name} ({result.material_code}): "
                f"Volume = {result.volume_m3:.6f} m3, "
                f"Mass = {result.mass_kg:.2f} kg ({result.mass_tonnes:.4f} tonnes), "
                f"Estimated Cost = {result.estimated_cost:.2f} {result.currency} "
                f"[{result.measurement_verification_status}]."
            )

            updated["agent_used"] = self.name
            updated["estimation_result"] = result.model_dump()
            updated["response_text"] = summary
            updated["model"] = "deterministic-estimation-engine"
            updated["rag_context_used"] = False
            updated["rag_status"] = "disabled"
            updated["citations"] = []
            updated["warnings"] = warnings
            return updated

        user_message = (updated.get("user_message") or "").strip()
        if not user_message:
            raise ValueError(
                "Either estimation_request or user_message is required for "
                "MeasurementEstimationAgent."
            )

        inspection_ctx: dict[str, Any] = dict(updated.get("inspection_context") or {})
        context_prefix = ""
        if inspection_ctx:
            lines = [f"- {k}: {v}" for k, v in inspection_ctx.items() if v is not None]
            if lines:
                context_prefix = "Measurement Context:\n" + "\n".join(lines) + "\n\n"

        llm_result = self.gemini_service.generate_text(
            f"{context_prefix}{user_message}",
            system_instruction=MEASUREMENT_SYSTEM_PROMPT,
            conversation_history=updated.get("conversation_history"),
        )

        warnings.append(
            "Quantitative calculations require the deterministic /api/v1/estimates/calculate "
            "engine; LLM responses do not compute authoritative material quantities."
        )
        updated["agent_used"] = self.name
        updated["response_text"] = llm_result.text
        updated["model"] = llm_result.model
        updated["rag_context_used"] = False
        updated["rag_status"] = "disabled"
        updated["citations"] = []
        updated["warnings"] = warnings
        return updated
