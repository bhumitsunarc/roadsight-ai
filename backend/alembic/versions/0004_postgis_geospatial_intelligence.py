"""Enable PostGIS spatial geometries, GiST indexes, and GPS provenance columns.

Revision ID: 0004_postgis_geo
Revises: 0003_yolo_det_seg
Create Date: 2026-12-11 17:10:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_postgis_geo"
down_revision: str | Sequence[str] | None = "0003_yolo_det_seg"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _column_exists(inspector: sa.Inspector, table: str, column: str) -> bool:
    return column in {col["name"] for col in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    is_pg = bind.dialect.name == "postgresql"

    # 1. GPS provenance & accuracy metadata columns across spatial entities
    if not _column_exists(inspector, "inspections", "gps_source"):
        op.add_column(
            "inspections",
            sa.Column(
                "gps_source", sa.String(length=32), server_default="none", nullable=False
            ),
        )
    if not _column_exists(inspector, "inspections", "gps_accuracy_m"):
        op.add_column("inspections", sa.Column("gps_accuracy_m", sa.Float(), nullable=True))

    if not _column_exists(inspector, "inspection_images", "gps_source"):
        op.add_column(
            "inspection_images",
            sa.Column(
                "gps_source", sa.String(length=32), server_default="none", nullable=False
            ),
        )
    if not _column_exists(inspector, "inspection_images", "gps_accuracy_m"):
        op.add_column(
            "inspection_images", sa.Column("gps_accuracy_m", sa.Float(), nullable=True)
        )

    if not _column_exists(inspector, "potholes", "gps_source"):
        op.add_column(
            "potholes",
            sa.Column(
                "gps_source", sa.String(length=48), server_default="none", nullable=False
            ),
        )
    if not _column_exists(inspector, "potholes", "gps_accuracy_m"):
        op.add_column("potholes", sa.Column("gps_accuracy_m", sa.Float(), nullable=True))
    if not _column_exists(inspector, "potholes", "gps_is_approximate"):
        op.add_column(
            "potholes",
            sa.Column(
                "gps_is_approximate",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            ),
        )

    if is_pg:
        available = {
            row[0]
            for row in bind.execute(
                sa.text("SELECT name FROM pg_available_extensions WHERE name = 'postgis'")
            ).fetchall()
        }
        if "postgis" not in available:
            raise RuntimeError(
                "PostGIS extension is not available in pg_available_extensions. "
                "Install PostGIS for PostgreSQL before running geospatial migration 0004."
            )

        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        op.execute(
            "ALTER TABLE roads ADD COLUMN IF NOT EXISTS route_geom geometry(LineString, 4326)"
        )
        op.execute(
            "ALTER TABLE inspections ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326)"
        )
        op.execute(
            "ALTER TABLE inspection_images ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326)"
        )
        op.execute(
            "ALTER TABLE potholes ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326)"
        )

        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_roads_route_geom ON roads USING gist (route_geom)"
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_inspections_geom ON inspections USING gist (geom)"
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_inspection_images_geom "
            "ON inspection_images USING gist (geom)"
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_potholes_geom ON potholes USING gist (geom)"
        )

        # Backfill geometries & provenance safely for pre-existing rows
        op.execute(
            """
            UPDATE inspections
            SET geom = ST_SetSRID(ST_MakePoint(longitude, latitude), 4326),
                gps_source = CASE WHEN gps_source = 'none' THEN 'manual' ELSE gps_source END
            WHERE geom IS NULL
              AND latitude IS NOT NULL AND longitude IS NOT NULL
              AND latitude BETWEEN -90.0 AND 90.0
              AND longitude BETWEEN -180.0 AND 180.0
            """
        )
        op.execute(
            """
            UPDATE inspection_images
            SET geom = ST_SetSRID(ST_MakePoint(longitude, latitude), 4326),
                gps_source = CASE WHEN gps_source = 'none' THEN 'exif' ELSE gps_source END
            WHERE geom IS NULL
              AND latitude IS NOT NULL AND longitude IS NOT NULL
              AND latitude BETWEEN -90.0 AND 90.0
              AND longitude BETWEEN -180.0 AND 180.0
            """
        )
        op.execute(
            """
            UPDATE potholes
            SET geom = ST_SetSRID(ST_MakePoint(longitude, latitude), 4326),
                gps_source = CASE WHEN gps_source = 'none' THEN 'manual' ELSE gps_source END
            WHERE geom IS NULL
              AND latitude IS NOT NULL AND longitude IS NOT NULL
              AND latitude BETWEEN -90.0 AND 90.0
              AND longitude BETWEEN -180.0 AND 180.0
            """
        )
        op.execute(
            """
            UPDATE roads
            SET route_geom = ST_SetSRID(
                ST_MakeLine(
                    ST_MakePoint(start_lng, start_lat),
                    ST_MakePoint(end_lng, end_lat)
                ),
                4326
            )
            WHERE route_geom IS NULL
              AND start_lat IS NOT NULL AND start_lng IS NOT NULL
              AND end_lat IS NOT NULL AND end_lng IS NOT NULL
              AND (start_lat <> end_lat OR start_lng <> end_lng)
            """
        )
    else:
        # Cross-dialect SQLite fallback columns so ORM metadata stays synchronized in unit tests
        if not _column_exists(inspector, "roads", "route_geom"):
            op.add_column("roads", sa.Column("route_geom", sa.Text(), nullable=True))
        if not _column_exists(inspector, "inspections", "geom"):
            op.add_column("inspections", sa.Column("geom", sa.Text(), nullable=True))
        if not _column_exists(inspector, "inspection_images", "geom"):
            op.add_column("inspection_images", sa.Column("geom", sa.Text(), nullable=True))
        if not _column_exists(inspector, "potholes", "geom"):
            op.add_column("potholes", sa.Column("geom", sa.Text(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        op.execute("DROP INDEX IF EXISTS ix_inspection_images_geom")
        op.execute("ALTER TABLE inspection_images DROP COLUMN IF EXISTS geom")
        # Keep 0001 conditional columns if already present from 0001; drop only 0004 indexes cleanly
        op.execute("DROP INDEX IF EXISTS ix_potholes_geom")
        op.execute("DROP INDEX IF EXISTS ix_inspections_geom")
        op.execute("DROP INDEX IF EXISTS ix_roads_route_geom")
    else:
        with op.batch_alter_table("potholes") as batch_op:
            if _column_exists(inspector, "potholes", "geom"):
                batch_op.drop_column("geom")
        with op.batch_alter_table("inspection_images") as batch_op:
            if _column_exists(inspector, "inspection_images", "geom"):
                batch_op.drop_column("geom")
        with op.batch_alter_table("inspections") as batch_op:
            if _column_exists(inspector, "inspections", "geom"):
                batch_op.drop_column("geom")
        with op.batch_alter_table("roads") as batch_op:
            if _column_exists(inspector, "roads", "route_geom"):
                batch_op.drop_column("route_geom")

    with op.batch_alter_table("potholes") as batch_op:
        if _column_exists(inspector, "potholes", "gps_is_approximate"):
            batch_op.drop_column("gps_is_approximate")
        if _column_exists(inspector, "potholes", "gps_accuracy_m"):
            batch_op.drop_column("gps_accuracy_m")
        if _column_exists(inspector, "potholes", "gps_source"):
            batch_op.drop_column("gps_source")

    with op.batch_alter_table("inspection_images") as batch_op:
        if _column_exists(inspector, "inspection_images", "gps_accuracy_m"):
            batch_op.drop_column("gps_accuracy_m")
        if _column_exists(inspector, "inspection_images", "gps_source"):
            batch_op.drop_column("gps_source")

    with op.batch_alter_table("inspections") as batch_op:
        if _column_exists(inspector, "inspections", "gps_accuracy_m"):
            batch_op.drop_column("gps_accuracy_m")
        if _column_exists(inspector, "inspections", "gps_source"):
            batch_op.drop_column("gps_source")
