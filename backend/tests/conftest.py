"""Shared pytest fixtures providing isolated SQLite DB and temporary local storage."""

from __future__ import annotations

from collections.abc import Callable, Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, reset_ai_service_cache
from app.core.config import Settings, get_settings
from app.db.init_db import init_db
from app.db.session import get_session_factory, reset_db_state
from app.main import create_app
from app.storage.local import LocalDiskStorageBackend


def make_test_settings(
    tmp_path: Path,
    *,
    database_url: str | None = None,
    storage_path: Path | None = None,
    gemini_api_key: str = "",
    gemini_model: str = "gemini-2.5-flash",
    gemini_rate_limit_rpm: int = 30,
    yolo_model_path: str | None = None,
    max_upload_size_mb: int = 50,
    storage_backend: str = "local",
) -> Settings:
    """Create isolated Settings backed strictly by temporary directories."""
    db_file = tmp_path / "test_roadsight.db"
    resolved_db_url = f"sqlite:///{db_file.as_posix()}" if database_url is None else database_url
    resolved_storage = (storage_path or (tmp_path / "uploads")).resolve()
    resolved_yolo = yolo_model_path or str((tmp_path / "nonexistent-yolo-weights.pt").resolve())
    return Settings(
        _env_file=None,
        ENVIRONMENT="test",
        DEBUG=False,
        DATABASE_URL=resolved_db_url,
        DB_ECHO=False,
        STORAGE_BACKEND=storage_backend,  # type: ignore[arg-type]
        LOCAL_STORAGE_PATH=str(resolved_storage),
        MAX_UPLOAD_SIZE_MB=max_upload_size_mb,
        GEMINI_API_KEY=gemini_api_key,
        GEMINI_MODEL=gemini_model,
        GEMINI_RATE_LIMIT_RPM=gemini_rate_limit_rpm,
        YOLO_MODEL_PATH=resolved_yolo,
        LOG_LEVEL="WARNING",
        LOG_FORMAT="text",
    )


@pytest.fixture(autouse=True)
def _isolate_global_caches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[None, None, None]:
    """Prevent any test from touching workspace ./storage or host env secrets."""
    db_file = tmp_path / "autouse_roadsight.db"
    upload_dir = tmp_path / "autouse_uploads"
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("LOCAL_STORAGE_PATH", str(upload_dir))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("YOLO_MODEL_PATH", str(tmp_path / "autouse_missing_yolo.pt"))
    monkeypatch.setenv("S3_BUCKET", "")
    monkeypatch.setenv("S3_ACCESS_KEY_ID", "")
    monkeypatch.setenv("S3_SECRET_ACCESS_KEY", "")

    get_settings.cache_clear()
    reset_db_state()
    reset_ai_service_cache()
    try:
        yield
    finally:
        get_settings.cache_clear()
        reset_db_state()
        reset_ai_service_cache()


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Default isolated test Settings with temp SQLite DB and temp local storage."""
    return make_test_settings(tmp_path)


@pytest.fixture
def db_engine(test_settings: Settings) -> Generator[Engine, None, None]:
    """Initialize a fresh SQLite schema + seeded reference materials per test."""
    from app.db.session import get_engine

    engine = get_engine(test_settings)
    assert engine is not None
    result = init_db(engine=engine, create_tables=True, seed_materials=True)
    assert result["initialized"] is True
    yield engine
    reset_db_state()


@pytest.fixture
def db_session(
    test_settings: Settings, db_engine: Engine
) -> Generator[Session, None, None]:
    """Provide a clean synchronous SQLAlchemy Session on the temp SQLite DB."""
    _ = db_engine
    factory = get_session_factory(test_settings)
    assert factory is not None
    with factory() as session:
        yield session


@pytest.fixture
def storage_backend(tmp_path: Path) -> LocalDiskStorageBackend:
    """Provide an isolated LocalDiskStorageBackend rooted inside tmp_path."""
    return LocalDiskStorageBackend(root_path=tmp_path / "storage_unit")


@pytest.fixture
def build_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[Callable[..., TestClient], None, None]:
    """Factory fixture building a TestClient with custom isolated Settings."""
    created_apps: list[FastAPI] = []

    def _factory(**overrides: Any) -> TestClient:
        settings = make_test_settings(tmp_path, **overrides)
        monkeypatch.setenv("DATABASE_URL", settings.DATABASE_URL)
        monkeypatch.setenv("LOCAL_STORAGE_PATH", settings.LOCAL_STORAGE_PATH)
        monkeypatch.setenv("STORAGE_BACKEND", settings.STORAGE_BACKEND)
        monkeypatch.setenv("GEMINI_API_KEY", settings.GEMINI_API_KEY)
        monkeypatch.setenv("GEMINI_MODEL", settings.GEMINI_MODEL)
        monkeypatch.setenv("GEMINI_RATE_LIMIT_RPM", str(settings.GEMINI_RATE_LIMIT_RPM))
        monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", str(settings.MAX_UPLOAD_SIZE_MB))

        get_settings.cache_clear()
        reset_db_state()
        reset_ai_service_cache()

        application = create_app()
        application.dependency_overrides[get_app_settings] = lambda: settings
        created_apps.append(application)
        return TestClient(application)

    yield _factory

    for application in created_apps:
        application.dependency_overrides.clear()
    reset_db_state()
    reset_ai_service_cache()


@pytest.fixture
def client(build_client: Callable[..., TestClient]) -> Generator[TestClient, None, None]:
    """Default TestClient backed by temp SQLite DB and temp local storage."""
    with build_client() as test_client:
        yield test_client
