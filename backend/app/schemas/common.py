"""Shared Pydantic v2 schemas for envelopes, timestamps, and pagination."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import inspect as sa_inspect


class ORMBaseSchema(BaseModel):
    """Base schema configured for SQLAlchemy 2.x ORM attribute hydration."""

    model_config = ConfigDict(from_attributes=True)


class IDResponse(BaseModel):
    """Minimal identifier response returned on resource creation."""

    id: str


class ListResponse(BaseModel):
    """Generic paginated list response wrapper."""

    items: list[dict[str, Any]]
    total: int
    page: int
    page_size: int


def orm_to_dict(instance: Any) -> dict[str, Any]:
    """Serialize mapped SQLAlchemy ORM column attributes into JSON-safe primitives."""
    mapper = sa_inspect(type(instance))
    data: dict[str, Any] = {}
    for attr in mapper.column_attrs:
        value = getattr(instance, attr.key)
        if isinstance(value, uuid.UUID):
            data[attr.key] = str(value)
        elif isinstance(value, datetime):
            data[attr.key] = value.isoformat()
        else:
            data[attr.key] = value
    return data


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
