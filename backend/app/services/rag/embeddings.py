"""Embedding provider abstractions and non-fabricating Gemini embedding client."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any

from google import genai
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.exceptions import AINotConfiguredError, AIServiceError
from app.services.ai.rate_limiter import RateLimiter


class EmbeddingNotConfiguredError(AINotConfiguredError):
    """Raised when an embedding call is attempted without a configured API key."""


class EmbeddingServiceError(AIServiceError):
    """Raised when the upstream embedding API call fails."""


class EmbeddingResult(BaseModel):
    """Vector embedding output returned by an EmbeddingProvider."""

    values: list[float]
    model: str
    dimensions: int


class EmbeddingProvider(ABC):
    """Abstract base class for text embedding providers."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when the embedding provider is configured for real requests."""

    @abstractmethod
    def embed_texts(self, texts: Sequence[str]) -> list[EmbeddingResult]:
        """Generate embedding vectors for a sequence of text strings."""


class GeminiEmbeddingProvider(EmbeddingProvider):
    """Google Gemini text embedding provider using google-genai SDK."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        api_key: str | None = None,
        model: str | None = None,
        rate_limiter: RateLimiter | None = None,
        client: Any | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._api_key = (
            api_key.strip() if api_key is not None else self._settings.GEMINI_API_KEY.strip()
        )
        self.model = (
            model or self._settings.GEMINI_EMBEDDING_MODEL
        ).strip() or "text-embedding-004"
        self.rate_limiter = rate_limiter or RateLimiter(
            max_requests=self._settings.GEMINI_RATE_LIMIT_RPM,
            window_seconds=60.0,
        )
        self._client: Any | None = client

    def is_configured(self) -> bool:
        if not self._api_key:
            return False
        placeholder_prefixes = ("your-", "replace-", "changeme", "dummy", "<")
        return not self._api_key.lower().startswith(placeholder_prefixes)

    def _get_client(self) -> genai.Client:
        if not self.is_configured():
            raise EmbeddingNotConfiguredError(
                "GEMINI_API_KEY is not configured; cannot generate embeddings."
            )
        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def embed_texts(self, texts: Sequence[str]) -> list[EmbeddingResult]:
        """Embed texts via Gemini API; never fabricates random vectors."""
        cleaned = [t.strip() for t in texts if t and t.strip()]
        if not cleaned:
            return []

        client = self._get_client()
        self.rate_limiter.acquire()

        try:
            response = client.models.embed_content(
                model=self.model,
                contents=cleaned,
            )
        except (EmbeddingNotConfiguredError, EmbeddingServiceError):
            raise
        except Exception as exc:
            raise EmbeddingServiceError(
                "Gemini embedding request failed.",
                details={"model": self.model, "error": str(exc)},
            ) from exc

        embeddings = getattr(response, "embeddings", None) or []
        results: list[EmbeddingResult] = []
        for emb in embeddings:
            values = list(getattr(emb, "values", []) or [])
            if not values:
                raise EmbeddingServiceError(
                    "Gemini returned an empty embedding vector.",
                    details={"model": self.model},
                )
            results.append(
                EmbeddingResult(
                    values=[float(v) for v in values],
                    model=self.model,
                    dimensions=len(values),
                )
            )
        return results
