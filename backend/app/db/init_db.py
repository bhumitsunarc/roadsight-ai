"""Idempotent database initialization and reference material catalog seeding."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Engine, inspect, select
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
                compacted_density_kg_m3=preset.compacted_density_kg_m3,
                default_compaction_allowance_pct=preset.default_compaction_allowance_pct,
                default_wastage_allowance_pct=preset.default_wastage_allowance_pct,
                unit_of_measure="kg",
                specifications=preset.specifications,
                is_active=True,
            )
            session.add(material)
            session.flush()
            materials_created += 1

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
