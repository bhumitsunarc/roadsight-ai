"""Idempotent database initialization and reference material catalog seeding."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Engine, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import app.models  # noqa: F401  -- ensure all 13 ORM models register on Base.metadata
from app.core.constants import DEFAULT_CURRENCY, MATERIAL_PRESETS
from app.core.logging import get_logger
from app.db.base import Base
from app.db.session import get_engine
from app.models.material import Material
from app.models.material_price import MaterialPrice

logger = get_logger("app.db.init_db")


def _ensure_sqlite_additive_columns(engine: Engine) -> None:
    """Safely add newly introduced columns to an existing local SQLite dev database."""
    if engine.dialect.name != "sqlite":
        return

    inspector = inspect(engine)
    additions: dict[str, list[tuple[str, str]]] = {
        "materials": [
            ("material_type", "VARCHAR(64) NOT NULL DEFAULT 'standard'"),
            ("loose_density_kg_m3", "FLOAT"),
            ("application_rate_kg_m2", "FLOAT"),
            ("specification_reference", "VARCHAR(200)"),
        ],
        "material_prices": [
            ("project_id", "CHAR(36)"),
            ("price_source", "VARCHAR(150)"),
            ("is_indicative", "BOOLEAN NOT NULL DEFAULT 1"),
        ],
        "measurements": [
            ("measurement_source", "VARCHAR(64) NOT NULL DEFAULT 'manual'"),
            ("calibration_method", "VARCHAR(64)"),
            ("reference_object_label", "VARCHAR(120)"),
            ("is_manually_verified", "BOOLEAN NOT NULL DEFAULT 0"),
            ("assumptions_json", "TEXT"),
        ],
        "inspection_images": [
            ("annotated_storage_key", "VARCHAR(512)"),
            ("detection_status", "VARCHAR(32) NOT NULL DEFAULT 'pending'"),
            ("detection_error", "TEXT"),
            ("cv_model_name", "VARCHAR(120)"),
            ("inference_time_ms", "FLOAT"),
            ("detected_count", "INTEGER NOT NULL DEFAULT 0"),
            ("last_detected_at", "DATETIME"),
            ("gps_source", "VARCHAR(32) NOT NULL DEFAULT 'none'"),
            ("gps_accuracy_m", "FLOAT"),
            ("geom", "TEXT"),
        ],
        "inspections": [
            ("gps_source", "VARCHAR(32) NOT NULL DEFAULT 'none'"),
            ("gps_accuracy_m", "FLOAT"),
            ("geom", "TEXT"),
        ],
        "roads": [
            ("route_geom", "TEXT"),
        ],
        "potholes": [
            ("detection_index", "INTEGER"),
            ("gps_source", "VARCHAR(48) NOT NULL DEFAULT 'none'"),
            ("gps_accuracy_m", "FLOAT"),
            ("gps_is_approximate", "BOOLEAN NOT NULL DEFAULT 0"),
            ("geom", "TEXT"),
        ],
    }

    with engine.begin() as conn:
        for table_name, cols in additions.items():
            if not inspector.has_table(table_name):
                continue
            existing = {col["name"] for col in inspector.get_columns(table_name)}
            for col_name, col_ddl in cols:
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}"))


def seed_reference_materials(session: Session) -> dict[str, int]:
    """Idempotently seed reference road repair materials and default prices.

    Only inserts catalog presets from app.core.constants.MATERIAL_PRESETS.
    Never fabricates users, projects, roads, inspections, potholes, or reports.
    """
    materials_created = 0
    prices_created = 0
    now = datetime.now(UTC)

    for preset in MATERIAL_PRESETS.values():
        material = session.scalar(select(Material).where(Material.code == preset.code))
        if material is None:
            material = Material(
                code=preset.code,
                name=preset.name,
                category=preset.category,
                material_type=preset.material_type,
                compacted_density_kg_m3=preset.compacted_density_kg_m3,
                loose_density_kg_m3=preset.loose_density_kg_m3,
                application_rate_kg_m2=preset.application_rate_kg_m2,
                default_compaction_allowance_pct=preset.default_compaction_allowance_pct,
                default_wastage_allowance_pct=preset.default_wastage_allowance_pct,
                unit_of_measure="kg",
                specification_reference=preset.specification_reference,
                specifications=preset.specifications,
                is_active=True,
            )
            session.add(material)
            session.flush()
            materials_created += 1
        else:
            # Backfill newly introduced specification columns without overwriting custom rates
            if material.material_type == "standard" and preset.material_type:
                material.material_type = preset.material_type
            if material.loose_density_kg_m3 is None and preset.loose_density_kg_m3 is not None:
                material.loose_density_kg_m3 = preset.loose_density_kg_m3
            if (
                material.application_rate_kg_m2 is None
                and preset.application_rate_kg_m2 is not None
            ):
                material.application_rate_kg_m2 = preset.application_rate_kg_m2
            if not material.specification_reference and preset.specification_reference:
                material.specification_reference = preset.specification_reference

        existing_price = session.scalar(
            select(MaterialPrice).where(
                MaterialPrice.material_id == material.id,
                MaterialPrice.region == "global",
                MaterialPrice.currency == DEFAULT_CURRENCY,
                MaterialPrice.is_current.is_(True),
            )
        )
        if existing_price is None:
            session.add(
                MaterialPrice(
                    material_id=material.id,
                    region="global",
                    currency=DEFAULT_CURRENCY,
                    price_per_kg=Decimal(str(preset.default_price_per_kg)),
                    supplier_name="RoadSight Reference Catalog",
                    price_source="Catalog Indicative Default",
                    is_indicative=True,
                    effective_from=now,
                    is_current=True,
                )
            )
            prices_created += 1

    return {
        "materials_created": materials_created,
        "prices_created": prices_created,
    }


def init_db(
    engine: Engine | None = None,
    *,
    create_tables: bool | None = None,
    seed_materials: bool = True,
) -> dict[str, Any]:
    """Initialize local database schema (SQLite/dev) and idempotent reference catalog.

    Never crashes application startup when DATABASE_URL is empty or PostgreSQL is unreachable.
    """
    target_engine = engine or get_engine()
    if target_engine is None:
        return {
            "initialized": False,
            "reason": "unconfigured",
            "materials_created": 0,
            "prices_created": 0,
        }

    dialect = target_engine.dialect.name
    should_create = create_tables if create_tables is not None else (dialect == "sqlite")

    try:
        if should_create:
            Base.metadata.create_all(bind=target_engine)
            _ensure_sqlite_additive_columns(target_engine)

        if not seed_materials:
            return {
                "initialized": True,
                "dialect": dialect,
                "materials_created": 0,
                "prices_created": 0,
            }

        inspector = inspect(target_engine)
        if not inspector.has_table("materials") or not inspector.has_table("material_prices"):
            logger.info(
                "Tables not yet migrated on %s; skipping reference material seeding.",
                dialect,
            )
            return {
                "initialized": False,
                "reason": "tables_not_migrated",
                "dialect": dialect,
                "materials_created": 0,
                "prices_created": 0,
            }

        with Session(bind=target_engine) as session:
            counts = seed_reference_materials(session)
            session.commit()

        return {
            "initialized": True,
            "dialect": dialect,
            **counts,
        }
    except SQLAlchemyError as exc:
        logger.warning("Database initialization skipped due to SQLAlchemy error: %s", exc)
        return {
            "initialized": False,
            "reason": "database_error",
            "dialect": dialect,
            "materials_created": 0,
            "prices_created": 0,
        }
