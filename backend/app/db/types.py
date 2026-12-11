"""Cross-dialect SQLAlchemy 2.x column types for PostgreSQL and SQLite portability."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import CHAR, JSON, Text
from sqlalchemy.dialects.postgresql import JSONB as PG_JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator, TypeEngine

try:
    from geoalchemy2 import Geometry as GeoAlchemyGeometry
except ImportError:  # pragma: no cover - geoalchemy2 is installed in backend environment
    GeoAlchemyGeometry = None  # type: ignore[assignment]


class GUID(TypeDecorator[uuid.UUID]):
    """Platform-independent UUID type.

    Uses PostgreSQL's native UUID(as_uuid=True) on PostgreSQL and CHAR(36) on SQLite
    and other dialects.
    """

    impl = CHAR(36)
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value: Any, dialect: Dialect) -> Any:
        if value is None:
            return None
        parsed = value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
        if dialect.name == "postgresql":
            return parsed
        return str(parsed)

    def process_result_value(self, value: Any, dialect: Dialect) -> uuid.UUID | None:
        if value is None:
            return None
        if isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(str(value))


class JSONDict(TypeDecorator[Any]):
    """Cross-dialect JSON column using JSONB on PostgreSQL and JSON on SQLite."""

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_JSONB())
        return dialect.type_descriptor(JSON())


class EmbeddingVector(TypeDecorator[list[float]]):
    """Portable embedding vector column with graceful SQLite/PostgreSQL fallback.

    Stores float vectors as JSON-encoded text when pgvector is not installed or when
    running on SQLite, while remaining compatible with pgvector columns provisioned
    conditionally via Alembic migrations.
    """

    impl = Text
    cache_ok = True

    def __init__(self, dimensions: int = 768) -> None:
        super().__init__()
        self.dimensions = dimensions

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Text())
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            return value
        if isinstance(value, (list, tuple)):
            return json.dumps([float(item) for item in value])
        raise ValueError("EmbeddingVector value must be a list/tuple of floats or None.")

    def process_result_value(self, value: Any, dialect: Dialect) -> list[float] | None:
        if value is None:
            return None
        if isinstance(value, list):
            return [float(item) for item in value]
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return None
            parsed = json.loads(stripped)
            if isinstance(parsed, list):
                return [float(item) for item in parsed]
        return None


class SpatialGeometry(TypeDecorator[Any]):
    """Cross-dialect PostGIS Geometry(SRID 4326) with clean SQLite WKT fallback."""

    impl = Text
    cache_ok = True

    def __init__(self, geometry_type: str = "POINT", srid: int = 4326) -> None:
        super().__init__()
        self.geometry_type = geometry_type.upper()
        self.srid = srid

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == "postgresql" and GeoAlchemyGeometry is not None:
            return dialect.type_descriptor(
                GeoAlchemyGeometry(
                    geometry_type=self.geometry_type,
                    srid=self.srid,
                    spatial_index=False,
                )
            )
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: Any, dialect: Dialect) -> Any:
        if value is None:
            return None
        if dialect.name == "postgresql":
            if isinstance(value, str) and not value.upper().startswith("SRID="):
                return f"SRID={self.srid};{value}"
            return value
        # SQLite stores WKT / EWKT string representation cleanly without SpatiaLite triggers
        if hasattr(value, "desc"):
            return str(value.desc)
        return str(value)

    def process_result_value(self, value: Any, dialect: Dialect) -> Any:
        if value is None:
            return None
        if dialect.name != "postgresql":
            return str(value)
        return value
