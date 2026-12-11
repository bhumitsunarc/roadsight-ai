"""Multimodal vision analysis supporting Gemini (with fallback) and OpenAI-compatible APIs."""

from __future__ import annotations

import base64
import json
import re
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.exceptions import AINotConfiguredError, AIServiceError
from app.core.logging import get_logger
from app.services.ai.gemini import GeminiService, GeminiServiceError

logger = get_logger("app.services.ai.vision")

DEFAULT_GEMINI_VISION_FALLBACKS: tuple[str, ...] = (
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
)

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


class PotholeVisionOutput(BaseModel):
    """Structured vision output compatible with Gemini response_schema constraints."""

    pothole_detected: bool
    estimated_pothole_count: int = 1
    damage_type: str = "pothole"
    severity: Literal["critical", "high", "medium", "low"] = "medium"
    confidence_score: float = 0.8
    estimated_length_m: float = 0.65
    estimated_width_m: float = 0.50
    estimated_depth_m: float = 0.06
    shape_mode: Literal["rectangular", "elliptical", "bowl_paraboloid"] = "bowl_paraboloid"
    surface_condition_observed: Literal[
        "dry", "damp", "wet", "standing_water", "unknown"
    ] = "unknown"
    road_surface_observed: Literal["asphalt", "concrete", "composite", "unknown"] = "asphalt"
    base_layer_damage_visible: bool = False
    recommended_material_code: str = "hot_mix_asphalt"
    condition_summary: str = ""
    material_rationale: str = ""
    recommended_repair_steps: list[str] = Field(default_factory=list)
    defect_x_min: float | None = None
    defect_y_min: float | None = None
    defect_x_max: float | None = None
    defect_y_max: float | None = None

    def clamped(self) -> PotholeVisionOutput:
        """Clamp estimated dimensions and confidence into safe physical bounds."""
        x1, y1, x2, y2 = (
            self.defect_x_min,
            self.defect_y_min,
            self.defect_x_max,
            self.defect_y_max,
        )
        valid_bbox = (
            x1 is not None
            and y1 is not None
            and x2 is not None
            and y2 is not None
            and 0.0 <= float(x1) < float(x2) <= 1.0
            and 0.0 <= float(y1) < float(y2) <= 1.0
        )
        return self.model_copy(
            update={
                "estimated_pothole_count": (
                    max(1, min(100, int(self.estimated_pothole_count)))
                    if self.pothole_detected
                    else 0
                ),
                "damage_type": (self.damage_type or "pothole").strip()[:64] or "pothole",
                "confidence_score": max(0.0, min(1.0, float(self.confidence_score))),
                "estimated_length_m": max(0.05, min(20.0, float(self.estimated_length_m))),
                "estimated_width_m": max(0.05, min(20.0, float(self.estimated_width_m))),
                "estimated_depth_m": max(0.01, min(2.0, float(self.estimated_depth_m))),
                "defect_x_min": round(float(x1), 4) if valid_bbox and x1 is not None else None,
                "defect_y_min": round(float(y1), 4) if valid_bbox and y1 is not None else None,
                "defect_x_max": round(float(x2), 4) if valid_bbox and x2 is not None else None,
                "defect_y_max": round(float(y2), 4) if valid_bbox and y2 is not None else None,
            }
        )


def _extract_json_object(raw_text: str) -> str:
    text = raw_text.strip()
    match = _JSON_BLOCK_RE.search(text)
    if match:
        text = match.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


class VisionAnalysisService:
    """Routes road-image analysis to Gemini (with fallback) or OpenAI-compatible vision APIs."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        gemini_service: GeminiService | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.gemini_service = gemini_service or GeminiService(settings=self.settings)

    def is_openai_compatible_configured(self) -> bool:
        return bool(
            self.settings.VISION_API_BASE_URL.strip()
            and self.settings.VISION_MODEL.strip()
        )

    def analyze_pothole_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        *,
        requested_model: str | None = None,
        system_instruction: str | None = None,
    ) -> tuple[PotholeVisionOutput, str]:
        """Analyze road image using selected provider/model; returns (output, model_used)."""
        choice = (requested_model or "").strip()

        use_openai_compat = (
            choice == "openai_compatible"
            or (
                choice in ("", "auto")
                and self.settings.VISION_PROVIDER == "openai_compatible"
            )
            or (
                choice in ("", "auto")
                and self.settings.VISION_PROVIDER == "auto"
                and not self.gemini_service.is_configured()
                and self.is_openai_compatible_configured()
            )
        )

        if use_openai_compat:
            output = self._analyze_with_openai_compatible(
                image_bytes,
                mime_type,
                prompt,
                system_instruction=system_instruction,
            )
            return output.clamped(), self.settings.VISION_MODEL.strip()

        if not self.gemini_service.is_configured():
            raise AINotConfiguredError(
                "No image analysis AI provider is configured. Set GEMINI_API_KEY "
                "or configure VISION_API_BASE_URL + VISION_MODEL in backend/.env."
            )

        candidates: list[str] = []
        if choice and choice != "auto":
            candidates.append(choice)
        if getattr(self.gemini_service, "model", None):
            candidates.append(str(self.gemini_service.model).strip())
        for fallback in DEFAULT_GEMINI_VISION_FALLBACKS:
            candidates.append(fallback)

        ordered_candidates = list(dict.fromkeys(c for c in candidates if c))
        last_error: Exception | None = None

        for idx, candidate_model in enumerate(ordered_candidates):
            try:
                result = self.gemini_service.analyze_image(
                    image_bytes,
                    mime_type,
                    prompt,
                    response_schema=PotholeVisionOutput,
                    system_instruction=system_instruction,
                    temperature=0.15,
                    model=candidate_model,
                )
                assert isinstance(result, PotholeVisionOutput)
                return result.clamped(), candidate_model
            except GeminiServiceError as exc:
                last_error = exc
                err_text = str(exc.details.get("error", ""))
                is_retriable_model_err = any(
                    marker in err_text
                    for marker in ("404", "NOT_FOUND", "503", "UNAVAILABLE", "high demand")
                )
                if is_retriable_model_err and idx < len(ordered_candidates) - 1:
                    logger.warning(
                        "Gemini vision model '%s' failed (%s); falling back to next model.",
                        candidate_model,
                        err_text[:120],
                    )
                    continue
                raise

        assert last_error is not None
        raise last_error

    def _analyze_with_openai_compatible(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        *,
        system_instruction: str | None = None,
    ) -> PotholeVisionOutput:
        base_url = self.settings.VISION_API_BASE_URL.strip().rstrip("/")
        model = self.settings.VISION_MODEL.strip()
        api_key = self.settings.VISION_API_KEY.strip() or "ollama"

        if not base_url or not model:
            raise AINotConfiguredError(
                "OpenAI-compatible vision model is not configured. "
                "Set VISION_API_BASE_URL and VISION_MODEL in backend/.env."
            )

        b64_data = base64.b64encode(image_bytes).decode("ascii")
        data_url = f"data:{mime_type};base64,{b64_data}"

        schema_hint = (
            "\n\nRespond ONLY with a valid JSON object matching these exact keys:\n"
            "{\n"
            '  "pothole_detected": boolean,\n'
            '  "estimated_pothole_count": integer,\n'
            '  "damage_type": string,\n'
            '  "severity": "critical" | "high" | "medium" | "low",\n'
            '  "confidence_score": number (0.0 to 1.0),\n'
            '  "estimated_length_m": number,\n'
            '  "estimated_width_m": number,\n'
            '  "estimated_depth_m": number,\n'
            '  "shape_mode": "rectangular" | "elliptical",\n'
            '  "recommended_material_code": string,\n'
            '  "condition_summary": string,\n'
            '  "material_rationale": string,\n'
            '  "recommended_repair_steps": string[],\n'
            '  "defect_x_min": number | null (0.0 to 1.0),\n'
            '  "defect_y_min": number | null (0.0 to 1.0),\n'
            '  "defect_x_max": number | null (0.0 to 1.0),\n'
            '  "defect_y_max": number | null (0.0 to 1.0)\n'
            "}"
        )

        messages: list[dict[str, Any]] = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt + schema_hint},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }
        )

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.15,
            "response_format": {"type": "json_object"},
        }

        try:
            with httpx.Client(timeout=90.0) as client:
                resp = client.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                # Retry without response_format if local provider rejects it
                if resp.status_code == 400 and "response_format" in resp.text:
                    payload.pop("response_format", None)
                    resp = client.post(
                        f"{base_url}/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                resp.raise_for_status()
                body = resp.json()
        except Exception as exc:
            logger.warning("OpenAI-compatible vision call failed (%s): %s", model, exc)
            raise AIServiceError(
                f"Vision model '{model}' image analysis failed.",
                details={"model": model, "base_url": base_url, "error": str(exc)},
            ) from exc

        try:
            content = body["choices"][0]["message"]["content"]
            parsed_json = json.loads(_extract_json_object(str(content)))
            return PotholeVisionOutput.model_validate(parsed_json)
        except Exception as exc:
            raise AIServiceError(
                f"Vision model '{model}' returned an invalid JSON response.",
                details={"model": model, "error": str(exc)},
            ) from exc
