"""Google Gemini service powered by the official google-genai SDK."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.exceptions import AINotConfiguredError, AIServiceError
from app.core.logging import get_logger
from app.services.ai.rate_limiter import GeminiRateLimitError, RateLimiter

logger = get_logger("app.services.ai.gemini")

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class GeminiNotConfiguredError(AINotConfiguredError):
    """Raised when GEMINI_API_KEY is missing or set to a placeholder."""


class GeminiServiceError(AIServiceError):
    """Raised when the upstream Gemini API fails."""


class GeminiTextResult(BaseModel):
    """Normalized text generation payload returned by GeminiService."""

    text: str
    model: str
    finish_reason: str | None = None
    usage_metadata: dict[str, int] = {}


class GeminiService:
    """Reusable wrapper around the official google-genai SDK."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        api_key: str | None = None,
        model: str | None = None,
        rate_limit_rpm: int | None = None,
        rate_limiter: RateLimiter | None = None,
        client: Any | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._api_key = (
            api_key.strip() if api_key is not None else self._settings.GEMINI_API_KEY.strip()
        )
        self.model = (model or self._settings.GEMINI_MODEL).strip() or "gemini-2.5-flash"
        self.rate_limit_rpm = (
            rate_limit_rpm
            if rate_limit_rpm is not None
            else self._settings.GEMINI_RATE_LIMIT_RPM
        )
        self.rate_limiter = rate_limiter or RateLimiter(
            max_requests=self.rate_limit_rpm,
            window_seconds=60.0,
        )
        self._client: Any | None = client

    def is_configured(self) -> bool:
        """Return True only when a real non-placeholder GEMINI_API_KEY is present."""
        if not self._api_key:
            return False
        placeholder_prefixes = ("your-", "replace-", "changeme", "dummy", "<")
        return not self._api_key.lower().startswith(placeholder_prefixes)

    def _get_client(self) -> genai.Client:
        if not self.is_configured():
            raise GeminiNotConfiguredError(
                "GEMINI_API_KEY is not configured on the backend. "
                "Set GEMINI_API_KEY in backend/.env to enable Gemini features."
            )
        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    @staticmethod
    def _extract_usage(response: Any) -> dict[str, int]:
        usage = getattr(response, "usage_metadata", None)
        if usage is None:
            return {}
        result: dict[str, int] = {}
        for attr in ("prompt_token_count", "candidates_token_count", "total_token_count"):
            val = getattr(usage, attr, None)
            if isinstance(val, int):
                result[attr] = val
        return result

    @staticmethod
    def _extract_finish_reason(response: Any) -> str | None:
        candidates = getattr(response, "candidates", None)
        if not candidates:
            return None
        reason = getattr(candidates[0], "finish_reason", None)
        return str(reason) if reason is not None else None

    @staticmethod
    def _format_contents(
        prompt: str,
        conversation_history: Sequence[dict[str, str]] | None = None,
    ) -> str | list[str]:
        if not conversation_history:
            return prompt
        lines: list[str] = []
        for turn in conversation_history:
            role = turn.get("role", "user").strip().upper()
            content = turn.get("content", "").strip()
            if content:
                lines.append(f"[{role}]: {content}")
        lines.append(f"[USER]: {prompt}")
        return "\n\n".join(lines)

    def generate_text(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
        temperature: float = 0.2,
        conversation_history: Sequence[dict[str, str]] | None = None,
        model: str | None = None,
    ) -> GeminiTextResult:
        """Generate a text response using Gemini after enforcing rate limiting."""
        client = self._get_client()
        self.rate_limiter.acquire()

        target_model = (model or self.model).strip()
        config = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_instruction,
        )
        contents = self._format_contents(prompt, conversation_history)

        try:
            response = client.models.generate_content(
                model=target_model,
                contents=contents,
                config=config,
            )
        except (GeminiNotConfiguredError, GeminiRateLimitError):
            raise
        except Exception as exc:
            logger.warning("Gemini generate_text failed: %s", exc)
            raise GeminiServiceError(
                "Gemini text generation failed.",
                details={"model": target_model, "error": str(exc)},
            ) from exc

        text = getattr(response, "text", None) or ""
        if not text.strip():
            raise GeminiServiceError(
                "Gemini returned an empty text response.",
                details={"model": target_model},
            )

        return GeminiTextResult(
            text=text.strip(),
            model=target_model,
            finish_reason=self._extract_finish_reason(response),
            usage_metadata=self._extract_usage(response),
        )

    def generate_structured(
        self,
        prompt: str,
        response_schema: type[SchemaT],
        *,
        system_instruction: str | None = None,
        temperature: float = 0.1,
        model: str | None = None,
    ) -> SchemaT:
        """Generate a schema-validated Pydantic object via Gemini structured output."""
        client = self._get_client()
        self.rate_limiter.acquire()

        target_model = (model or self.model).strip()
        config = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        try:
            response = client.models.generate_content(
                model=target_model,
                contents=prompt,
                config=config,
            )
        except (GeminiNotConfiguredError, GeminiRateLimitError):
            raise
        except Exception as exc:
            logger.warning("Gemini generate_structured failed: %s", exc)
            raise GeminiServiceError(
                "Gemini structured generation failed.",
                details={
                    "model": target_model,
                    "schema": response_schema.__name__,
                    "error": str(exc),
                },
            ) from exc

        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, response_schema):
            return parsed

        raw_text = getattr(response, "text", None) or ""
        if not raw_text.strip():
            raise GeminiServiceError(
                "Gemini returned an empty structured response.",
                details={"model": target_model, "schema": response_schema.__name__},
            )
        try:
            return response_schema.model_validate_json(raw_text)
        except Exception as exc:
            raise GeminiServiceError(
                "Gemini structured response did not match expected JSON schema.",
                details={
                    "model": target_model,
                    "schema": response_schema.__name__,
                    "error": str(exc),
                },
            ) from exc

    def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        *,
        response_schema: type[SchemaT] | None = None,
        system_instruction: str | None = None,
        temperature: float = 0.2,
        model: str | None = None,
    ) -> GeminiTextResult | SchemaT:
        """Run multimodal road-image analysis using raw bytes + MIME type."""
        if not image_bytes:
            raise ValueError("image_bytes must not be empty.")
        if not mime_type or not mime_type.startswith("image/"):
            raise ValueError("mime_type must be a valid image/* MIME type.")

        client = self._get_client()
        self.rate_limiter.acquire()

        target_model = (model or self.model).strip()
        image_part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        config_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "system_instruction": system_instruction,
        }
        if response_schema is not None:
            config_kwargs["response_mime_type"] = "application/json"
            config_kwargs["response_schema"] = response_schema

        config = types.GenerateContentConfig(**config_kwargs)

        try:
            response = client.models.generate_content(
                model=target_model,
                contents=[image_part, prompt],
                config=config,
            )
        except (GeminiNotConfiguredError, GeminiRateLimitError):
            raise
        except Exception as exc:
            logger.warning("Gemini analyze_image failed: %s", exc)
            raise GeminiServiceError(
                "Gemini multimodal image analysis failed.",
                details={"model": target_model, "mime_type": mime_type, "error": str(exc)},
            ) from exc

        if response_schema is not None:
            parsed = getattr(response, "parsed", None)
            if isinstance(parsed, response_schema):
                return parsed
            raw_text = getattr(response, "text", None) or ""
            try:
                return response_schema.model_validate_json(raw_text)
            except Exception as exc:
                raise GeminiServiceError(
                    "Gemini multimodal structured output failed schema validation.",
                    details={"model": target_model, "error": str(exc)},
                ) from exc

        text = getattr(response, "text", None) or ""
        if not text.strip():
            raise GeminiServiceError(
                "Gemini returned an empty multimodal response.",
                details={"model": target_model},
            )
        return GeminiTextResult(
            text=text.strip(),
            model=target_model,
            finish_reason=self._extract_finish_reason(response),
            usage_metadata=self._extract_usage(response),
        )
