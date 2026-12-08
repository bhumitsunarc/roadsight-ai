"""Database package exports."""

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.init_db import init_db, seed_reference_materials
from app.db.session import (
    check_database_health,
    create_sync_engine,
    get_db,
    get_engine,
    get_session_factory,
    reset_db_state,
)
from app.db.types import GUID, EmbeddingVector, JSONDict

__all__ = [
    "Base",
    "EmbeddingVector",
    "GUID",
    "JSONDict",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
    "check_database_health",
    "create_sync_engine",
    "get_db",
    "get_engine",
    "get_session_factory",
    "init_db",
    "reset_db_state",
    "seed_reference_materials",
]
