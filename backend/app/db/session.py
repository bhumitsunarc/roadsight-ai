"""Synchronous SQLAlchemy 2.x engine, session management, and database health probe."""

from __future__ import annotations

import threading
import time
from collections.abc import Generator
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.exceptions import DatabaseUnavailableError
from app.core.logging import get_logger

logger = get_logger("app.db.session")

_state_lock = threading.Lock()
_cached_url: str | None = None
_cached_echo: bool | None = None
_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def _detect_dialect(database_url: str) -> str:
    if not database_url:
        return "none"
    try:
        backend = make_url(database_url).get_backend_name()
        if backend.startswith("postgres"):
            return "postgresql"
        return backend
    except Exception:
        lowered = database_url.lower()
        if lowered.startswith("postgres"):
            return "postgresql"
        if lowered.startswith("sqlite"):
            return "sqlite"
        return "unknown"


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    try:
        parsed = make_url(database_url)
    except Exception:
        return
    if parsed.get_backend_name() != "sqlite":
        return
    db_path = parsed.database
    if not db_path or db_path == ":memory:" or db_path.startswith("file::memory:"):
        return
    Path(db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def _has_connect_timeout_query(database_url: str) -> bool:
    try:
        return "connect_timeout" in make_url(database_url).query
    except Exception:
        return "connect_timeout=" in database_url.lower()


def create_sync_engine(
    database_url: str,
    *,
    echo: bool = False,
    connect_args: dict[str, Any] | None = None,
) -> Engine | None:
    """Create a synchronous SQLAlchemy 2.x Engine, or return None if unconfigured."""
    normalized = (database_url or "").strip()
    if not normalized:
        return None

    dialect = _detect_dialect(normalized)
    merged_connect_args: dict[str, Any] = dict(connect_args or {})
    if dialect == "sqlite":
        _ensure_sqlite_parent_dir(normalized)
        merged_connect_args.setdefault("check_same_thread", False)
        engine = create_engine(
            normalized,
            echo=echo,
            future=True,
            connect_args=merged_connect_args,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    if dialect == "postgresql" and not _has_connect_timeout_query(normalized):
        merged_connect_args.setdefault("connect_timeout", 3)

    return create_engine(
        normalized,
        echo=echo,
        future=True,
        pool_pre_ping=True,
        connect_args=merged_connect_args,
    )


def get_engine(settings: Settings | None = None) -> Engine | None:
    """Return the cached synchronous Engine, or None when DATABASE_URL is empty/invalid."""
    global _cached_url, _cached_echo, _engine, _session_factory

    active_settings = settings or get_settings()
    database_url = active_settings.DATABASE_URL.strip()
    echo = active_settings.DB_ECHO

    with _state_lock:
        if (
            _cached_url == database_url
            and _cached_echo == echo
            and (_engine is not None or not database_url)
        ):
            return _engine

        if _engine is not None:
            _engine.dispose()
            _engine = None
            _session_factory = None

        _cached_url = database_url
        _cached_echo = echo

        if not database_url:
            return None

        try:
            _engine = create_sync_engine(database_url, echo=echo)
            if _engine is not None:
                _session_factory = sessionmaker(
                    bind=_engine,
                    autoflush=False,
                    autocommit=False,
                    expire_on_commit=False,
                    class_=Session,
                )
        except Exception as exc:
            logger.warning("Failed to initialize database engine: %s", exc)
            _engine = None
            _session_factory = None

        return _engine


def get_session_factory(settings: Settings | None = None) -> sessionmaker[Session] | None:
    """Return the cached synchronous sessionmaker, or None if database is unconfigured."""
    engine = get_engine(settings)
    if engine is None:
        return None
    with _state_lock:
        return _session_factory


def reset_db_state() -> None:
    """Dispose and clear cached engine/sessionmaker state (used in tests or settings reload)."""
    global _cached_url, _cached_echo, _engine, _session_factory
    with _state_lock:
        if _engine is not None:
            _engine.dispose()
        _cached_url = None
        _cached_echo = None
        _engine = None
        _session_factory = None


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a synchronous SQLAlchemy Session."""
    factory = get_session_factory()
    if factory is None:
        raise DatabaseUnavailableError(
            "Database is not configured. Set DATABASE_URL to enable database endpoints."
        )
    session = factory()
    try:
        yield session
    finally:
        session.close()


def check_database_health(settings: Settings | None = None) -> dict[str, Any]:
    """Probe database connectivity and extension availability without raising."""
    active_settings = settings or get_settings()
    database_url = active_settings.DATABASE_URL.strip()

    if not database_url:
        return {
            "status": "unconfigured",
            "configured": False,
            "reachable": False,
            "dialect": "none",
            "latency_ms": None,
            "extensions": {"postgis": None, "pgvector": None},
            "message": "DATABASE_URL is not configured.",
        }

    dialect = _detect_dialect(database_url)
    engine = get_engine(active_settings)
    if engine is None:
        return {
            "status": "unreachable",
            "configured": True,
            "reachable": False,
            "dialect": dialect,
            "latency_ms": None,
            "extensions": {"postgis": None, "pgvector": None},
            "message": "Database engine could not be initialized.",
        }

    start = time.perf_counter()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            extensions: dict[str, bool | None] = {"postgis": None, "pgvector": None}
            if conn.dialect.name == "postgresql":
                rows = conn.execute(
                    text(
                        "SELECT extname FROM pg_extension "
                        "WHERE extname IN ('postgis', 'vector')"
                    )
                ).fetchall()
                installed = {row[0] for row in rows}
                extensions = {
                    "postgis": "postgis" in installed,
                    "pgvector": "vector" in installed,
                }
        return {
            "status": "healthy",
            "configured": True,
            "reachable": True,
            "dialect": engine.dialect.name,
            "latency_ms": latency_ms,
            "extensions": extensions,
            "message": "Database connection is healthy.",
        }
    except SQLAlchemyError as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        logger.warning("Database health check failed (%s): %s", dialect, exc)
        return {
            "status": "unreachable",
            "configured": True,
            "reachable": False,
            "dialect": dialect,
            "latency_ms": latency_ms,
            "extensions": {"postgis": None, "pgvector": None},
            "message": "Database is configured but currently unreachable.",
        }
    except Exception as exc:
        logger.warning("Unexpected database health check error (%s): %s", dialect, exc)
        return {
            "status": "unreachable",
            "configured": True,
            "reachable": False,
            "dialect": dialect,
            "latency_ms": None,
            "extensions": {"postgis": None, "pgvector": None},
            "message": "Database probe encountered a connection error.",
        }
