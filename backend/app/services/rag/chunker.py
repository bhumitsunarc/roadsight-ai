"""Deterministic sliding-window text chunker for RAG ingestion."""

from __future__ import annotations

import math
from typing import Any

from pydantic import BaseModel, Field


class TextChunk(BaseModel):
    """Single deterministic chunk produced from an extracted document."""

    chunk_index: int = Field(ge=0)
    content: str
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    token_estimate: int = Field(ge=1)
    metadata: dict[str, Any] = {}


class TextChunker:
    """Deterministic sliding-window chunker with soft word/newline boundary alignment."""

    def __init__(self, chunk_size: int = 1000, overlap: int = 150) -> None:
        if chunk_size < 1:
            raise ValueError("chunk_size must be >= 1.")
        if overlap < 0 or overlap >= chunk_size:
            raise ValueError("overlap must satisfy 0 <= overlap < chunk_size.")
        self.chunk_size = chunk_size
        self.overlap = overlap

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Approximate token count deterministically without external tokenizer calls."""
        if not text.strip():
            return 1
        return max(1, math.ceil(len(text) / 4))

    def chunk(
        self,
        text: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> list[TextChunk]:
        """Split text into deterministic overlapping chunks."""
        normalized = text.strip()
        if not normalized:
            return []

        base_meta = dict(metadata or {})
        chunks: list[TextChunk] = []
        length = len(normalized)
        start = 0
        chunk_idx = 0

        while start < length:
            raw_end = min(start + self.chunk_size, length)
            end = raw_end

            if raw_end < length:
                # Prefer breaking at a newline or whitespace near the end of the window
                min_break = start + max(1, self.chunk_size // 2)
                newline_pos = normalized.rfind("\n", min_break, raw_end)
                space_pos = normalized.rfind(" ", min_break, raw_end)
                boundary = max(newline_pos, space_pos)
                if boundary > start:
                    end = boundary

            segment = normalized[start:end].strip()
            if segment:
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_idx,
                        content=segment,
                        char_start=start,
                        char_end=end,
                        token_estimate=self.estimate_tokens(segment),
                        metadata=dict(base_meta),
                    )
                )
                chunk_idx += 1

            if end >= length:
                break

            next_start = max(start + 1, end - self.overlap)
            # Align next_start forward past partial whitespace if needed
            while next_start < length and normalized[next_start].isspace():
                next_start += 1
            if next_start <= start:
                next_start = end
            start = next_start

        return chunks
