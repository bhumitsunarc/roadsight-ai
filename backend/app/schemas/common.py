"""Shared Pydantic v2 schemas for envelopes, timestamps, and pagination."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ORMBaseSchema(BaseModel):
    """Base schema configured for SQLAlchemy 2.x ORM attribute hydration."""

    model_config = ConfigDict(from_attributes=True)


class ErrorDetail(BaseModel):
    """Structured error detail payload inside the unified error envelope."""

    code: str
    message: str
    details: dict[str, Any] | list[Any] = Field(default_factory=dict)
    request_id: str
    timestamp: datetime


class ErrorEnvelope(BaseModel):
    """Unified error response returned on all 4xx/5xx API failures."""

    error: ErrorDetail
