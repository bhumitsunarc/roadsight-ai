"""Database schema, ORM constraints, and Alembic round-trip tests."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import LargeBinary, create_engine, event, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.constants import MATERIAL_PRESETS
from app.db.base import Base
from app.models import (
    DocumentChunk,
    Inspection,
    InspectionImage,
    KnowledgeDocument,
    Material,
    Measurement,
    Pothole,
    Project,
    User,
)

EXPECTED_13_TABLES = {
    "users",
    "projects",
    "roads",
    "inspections",
    "inspection_images",
    "potholes",
    "measurements",
    "materials",
    "material_prices",
    "estimates",
    "reports",
    "knowledge_documents",
    "document_chunks",
}


def test_all_13_tables_created_and_reference_materials_seeded(
    db_session: Session,
) -> None:
    inspector = inspect(db_session.get_bind())
    tables = set(inspector.get_table_names())
    assert EXPECTED_13_TABLES.issubset(tables)
    assert len(tables & EXPECTED_13_TABLES) == 13

    materials = db_session.query(Material).all()
    assert {m.code for m in materials} == set(MATERIAL_PRESETS.keys())


def test_uuid_primary_keys_and_inspection_image_has_no_binary_column(
    db_session: Session,
) -> None:
    for col in InspectionImage.__table__.columns:
        assert not isinstance(col.type, LargeBinary), (
            f"InspectionImage.{col.name} must not store LargeBinary data"
        )
        assert "BLOB" not in str(col.type).upper()
        assert "BYTEA" not in str(col.type).upper()

    user = User(email="inspector@roadsight.test", full_name="Field Engineer")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    assert isinstance(user.id, uuid.UUID)


def test_foreign_key_enforcement_and_cascade_or_set_null(db_session: Session) -> None:
    # Orphan InspectionImage with missing inspection_id must fail under PRAGMA foreign_keys=ON
    orphan_img = InspectionImage(
        inspection_id=uuid.uuid4(),
        media_type="image",
        original_filename="road.png",
        mime_type="image/png",
        file_size_bytes=128,
        sha256_checksum="a" * 64,
        storage_backend="local",
        storage_key=f"inspections/{uuid.uuid4()}/orphan.png",
    )
    db_session.add(orphan_img)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    project = Project(name="Corridor Alpha", code="CORR-001")
    db_session.add(project)
    db_session.flush()

    inspection = Inspection(title="Corridor Inspection 1", project_id=project.id)
    db_session.add(inspection)
    db_session.flush()

    image = InspectionImage(
        inspection_id=inspection.id,
        media_type="image",
        original_filename="frame.jpg",
        mime_type="image/jpeg",
        file_size_bytes=256,
        sha256_checksum="b" * 64,
        storage_backend="local",
        storage_key=f"inspections/{inspection.id}/frame.jpg",
    )
    db_session.add(image)
    db_session.flush()

    pothole = Pothole(inspection_id=inspection.id, image_id=image.id, severity="high")
    db_session.add(pothole)
    db_session.flush()

    measurement = Measurement(
        pothole_id=pothole.id,
        length_m=0.5,
        width_m=0.4,
        depth_m=0.05,
        volume_m3=0.01,
    )
    db_session.add(measurement)
    db_session.commit()

    # Deleting project sets inspection.project_id to NULL rather than deleting inspection
    db_session.delete(project)
    db_session.commit()
    db_session.refresh(inspection)
    assert inspection.project_id is None

    # Deleting inspection cascades to image, pothole, and measurement
    inspection_id = inspection.id
    db_session.delete(inspection)
    db_session.commit()
    assert db_session.query(InspectionImage).filter_by(inspection_id=inspection_id).count() == 0
    assert db_session.query(Pothole).filter_by(inspection_id=inspection_id).count() == 0
    assert db_session.query(Measurement).count() == 0


def test_unique_constraints_enforced(db_session: Session) -> None:
    # Duplicate user email
    db_session.add(User(email="dup@roadsight.test", clerk_user_id="clerk_1"))
    db_session.commit()

    db_session.add(User(email="dup@roadsight.test", clerk_user_id="clerk_2"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Duplicate clerk_user_id
    db_session.add(User(email="other@roadsight.test", clerk_user_id="clerk_1"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Duplicate material code
    db_session.add(
        Material(
            code="hot_mix_asphalt",
            name="Duplicate HMA",
            compacted_density_kg_m3=2350.0,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Duplicate (document_id, chunk_index) on document_chunks
    doc = KnowledgeDocument(
        title="DOT Spec",
        source_filename="spec.txt",
        mime_type="text/plain",
        storage_key="docs/spec.txt",
    )
    db_session.add(doc)
    db_session.flush()

    db_session.add(DocumentChunk(document_id=doc.id, chunk_index=0, content="Chunk zero"))
    db_session.commit()

    db_session.add(DocumentChunk(document_id=doc.id, chunk_index=0, content="Duplicate zero"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_alembic_upgrade_downgrade_roundtrip_on_temp_sqlite(tmp_path: Path) -> None:
    backend_root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "alembic_roundtrip.db"
    sqlite_url = f"sqlite:///{db_path.as_posix()}"

    cfg = Config(str(backend_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_root / "alembic"))
    cfg.set_main_option("sqlalchemy.url", sqlite_url)

    command.upgrade(cfg, "head")

    engine = create_engine(sqlite_url)

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn: object, _rec: object) -> None:
        cursor = dbapi_conn.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    try:
        tables_after_up = set(inspect(engine).get_table_names())
        assert EXPECTED_13_TABLES.issubset(tables_after_up)
        assert "alembic_version" in tables_after_up
        assert set(Base.metadata.tables.keys()) == EXPECTED_13_TABLES

        command.downgrade(cfg, "base")
        tables_after_down = set(inspect(engine).get_table_names())
        assert not (tables_after_down & EXPECTED_13_TABLES)

        command.upgrade(cfg, "head")
        tables_after_reup = set(inspect(engine).get_table_names())
        assert EXPECTED_13_TABLES.issubset(tables_after_reup)
    finally:
        engine.dispose()
