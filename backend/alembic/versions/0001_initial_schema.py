"""Initial schema for all 13 RoadSight AI tables with optional PostGIS/pgvector.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-07 12:45:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.db.types import GUID, EmbeddingVector, JSONDict

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. users
    op.create_table(
        "users",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("clerk_user_id", sa.String(length=128), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=True),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("organization", sa.String(length=200), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    op.create_index("ix_users_clerk_user_id", "users", ["clerk_user_id"], unique=True)
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # 2. projects
    op.create_table(
        "projects",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("owner_id", GUID(), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=True),
        sa.Column("region", sa.String(length=120), nullable=True),
        sa.Column("jurisdiction", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.id"], name="fk_projects_owner_id_users", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_projects"),
    )
    op.create_index("ix_projects_owner_id", "projects", ["owner_id"], unique=False)
    op.create_index("ix_projects_code", "projects", ["code"], unique=True)
    op.create_index("ix_projects_status", "projects", ["status"], unique=False)

    # 3. roads
    op.create_table(
        "roads",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("project_id", GUID(), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("road_code", sa.String(length=64), nullable=True),
        sa.Column("surface_type", sa.String(length=64), nullable=False),
        sa.Column("length_km", sa.Float(), nullable=True),
        sa.Column("lanes", sa.Integer(), nullable=True),
        sa.Column("start_lat", sa.Float(), nullable=True),
        sa.Column("start_lng", sa.Float(), nullable=True),
        sa.Column("end_lat", sa.Float(), nullable=True),
        sa.Column("end_lng", sa.Float(), nullable=True),
        sa.Column("route_geojson", JSONDict(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_roads_project_id_projects",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_roads"),
    )
    op.create_index("ix_roads_project_id", "roads", ["project_id"], unique=False)
    op.create_index("ix_roads_name", "roads", ["name"], unique=False)
    op.create_index("ix_roads_road_code", "roads", ["road_code"], unique=False)

    # 4. inspections
    op.create_table(
        "inspections",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("project_id", GUID(), nullable=True),
        sa.Column("road_id", GUID(), nullable=True),
        sa.Column("created_by_id", GUID(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("road_name_snapshot", sa.String(length=200), nullable=True),
        sa.Column("inspector_name", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("capture_source", sa.String(length=32), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("geometry_geojson", JSONDict(), nullable=True),
        sa.Column("weather_conditions", sa.String(length=100), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="ck_inspections_latitude_range",
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="ck_inspections_longitude_range",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name="fk_inspections_created_by_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_inspections_project_id_projects",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["road_id"],
            ["roads.id"],
            name="fk_inspections_road_id_roads",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_inspections"),
    )
    op.create_index("ix_inspections_project_id", "inspections", ["project_id"], unique=False)
    op.create_index("ix_inspections_road_id", "inspections", ["road_id"], unique=False)
    op.create_index("ix_inspections_created_by_id", "inspections", ["created_by_id"], unique=False)
    op.create_index("ix_inspections_status", "inspections", ["status"], unique=False)
    op.create_index(
        "ix_inspections_status_created_at", "inspections", ["status", "created_at"], unique=False
    )
    op.create_index(
        "ix_inspections_project_id_road_id", "inspections", ["project_id", "road_id"], unique=False
    )

    # 5. inspection_images
    op.create_table(
        "inspection_images",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("inspection_id", GUID(), nullable=False),
        sa.Column("media_type", sa.String(length=16), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("storage_backend", sa.String(length=32), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("width_px", sa.Integer(), nullable=True),
        sa.Column("height_px", sa.Integer(), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calibration_status", sa.String(length=32), nullable=False),
        sa.Column("exif_metadata", JSONDict(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "file_size_bytes >= 0",
            name="ck_inspection_images_file_size_non_negative",
        ),
        sa.CheckConstraint(
            "media_type IN ('image', 'video')", name="ck_inspection_images_valid_media_type"
        ),
        sa.ForeignKeyConstraint(
            ["inspection_id"],
            ["inspections.id"],
            name="fk_inspection_images_inspection_id_inspections",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_inspection_images"),
        sa.UniqueConstraint("storage_key", name="uq_inspection_images_storage_key"),
    )
    op.create_index(
        "ix_inspection_images_inspection_id", "inspection_images", ["inspection_id"], unique=False
    )
    op.create_index(
        "ix_inspection_images_sha256_checksum",
        "inspection_images",
        ["sha256_checksum"],
        unique=False,
    )

    # 6. potholes
    op.create_table(
        "potholes",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("inspection_id", GUID(), nullable=False),
        sa.Column("image_id", GUID(), nullable=True),
        sa.Column("road_id", GUID(), nullable=True),
        sa.Column("label", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("detection_source", sa.String(length=64), nullable=False),
        sa.Column("bbox_json", JSONDict(), nullable=True),
        sa.Column("segmentation_polygon_json", JSONDict(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("geometry_geojson", JSONDict(), nullable=True),
        sa.Column("repair_status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0.0 AND confidence_score <= 1.0)",
            name="ck_potholes_confidence_range",
        ),
        sa.CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="ck_potholes_latitude_range",
        ),
        sa.CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="ck_potholes_longitude_range",
        ),
        sa.ForeignKeyConstraint(
            ["image_id"],
            ["inspection_images.id"],
            name="fk_potholes_image_id_inspection_images",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["inspection_id"],
            ["inspections.id"],
            name="fk_potholes_inspection_id_inspections",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["road_id"], ["roads.id"], name="fk_potholes_road_id_roads", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_potholes"),
    )
    op.create_index("ix_potholes_inspection_id", "potholes", ["inspection_id"], unique=False)
    op.create_index("ix_potholes_image_id", "potholes", ["image_id"], unique=False)
    op.create_index("ix_potholes_road_id", "potholes", ["road_id"], unique=False)
    op.create_index("ix_potholes_severity", "potholes", ["severity"], unique=False)
    op.create_index("ix_potholes_repair_status", "potholes", ["repair_status"], unique=False)

    # 7. measurements
    op.create_table(
        "measurements",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("pothole_id", GUID(), nullable=False),
        sa.Column("length_m", sa.Float(), nullable=False),
        sa.Column("width_m", sa.Float(), nullable=False),
        sa.Column("depth_m", sa.Float(), nullable=False),
        sa.Column("surface_area_m2", sa.Float(), nullable=True),
        sa.Column("volume_m3", sa.Float(), nullable=False),
        sa.Column("methodology", sa.String(length=64), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("calibration_status", sa.String(length=32), nullable=False),
        sa.Column("calibration_reference", sa.String(length=200), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("pixel_gsd_mm", sa.Float(), nullable=True),
        sa.Column("raw_inputs_json", JSONDict(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("length_m > 0", name="ck_measurements_length_positive"),
        sa.CheckConstraint("width_m > 0", name="ck_measurements_width_positive"),
        sa.CheckConstraint("depth_m > 0", name="ck_measurements_depth_positive"),
        sa.CheckConstraint("volume_m3 > 0", name="ck_measurements_volume_positive"),
        sa.ForeignKeyConstraint(
            ["pothole_id"],
            ["potholes.id"],
            name="fk_measurements_pothole_id_potholes",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_measurements"),
    )
    op.create_index("ix_measurements_pothole_id", "measurements", ["pothole_id"], unique=False)
    op.create_index(
        "ix_measurements_verification_status",
        "measurements",
        ["verification_status"],
        unique=False,
    )

    # 8. materials
    op.create_table(
        "materials",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("compacted_density_kg_m3", sa.Float(), nullable=False),
        sa.Column("default_compaction_allowance_pct", sa.Float(), nullable=False),
        sa.Column("default_wastage_allowance_pct", sa.Float(), nullable=False),
        sa.Column("unit_of_measure", sa.String(length=16), nullable=False),
        sa.Column("specifications", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("compacted_density_kg_m3 > 0", name="ck_materials_density_positive"),
        sa.PrimaryKeyConstraint("id", name="pk_materials"),
    )
    op.create_index("ix_materials_code", "materials", ["code"], unique=True)

    # 9. material_prices
    op.create_table(
        "material_prices",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("material_id", GUID(), nullable=False),
        sa.Column("region", sa.String(length=120), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("price_per_kg", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("supplier_name", sa.String(length=150), nullable=True),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("price_per_kg >= 0", name="ck_material_prices_price_non_negative"),
        sa.ForeignKeyConstraint(
            ["material_id"],
            ["materials.id"],
            name="fk_material_prices_material_id_materials",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_material_prices"),
    )
    op.create_index(
        "ix_material_prices_material_id", "material_prices", ["material_id"], unique=False
    )
    op.create_index(
        "ix_material_prices_is_current", "material_prices", ["is_current"], unique=False
    )

    # 10. estimates
    op.create_table(
        "estimates",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("inspection_id", GUID(), nullable=True),
        sa.Column("pothole_id", GUID(), nullable=True),
        sa.Column("measurement_id", GUID(), nullable=True),
        sa.Column("material_id", GUID(), nullable=True),
        sa.Column("created_by_id", GUID(), nullable=True),
        sa.Column("material_code", sa.String(length=64), nullable=False),
        sa.Column("material_name", sa.String(length=150), nullable=False),
        sa.Column("volume_m3", sa.Float(), nullable=False),
        sa.Column("compacted_density_kg_m3", sa.Float(), nullable=False),
        sa.Column("compaction_allowance_pct", sa.Float(), nullable=False),
        sa.Column("wastage_allowance_pct", sa.Float(), nullable=False),
        sa.Column("applicable_allowance_factor", sa.Float(), nullable=False),
        sa.Column("mass_kg", sa.Float(), nullable=False),
        sa.Column("price_per_kg", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("estimated_cost", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("breakdown_json", JSONDict(), nullable=False),
        sa.Column("assumptions_json", JSONDict(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("volume_m3 > 0", name="ck_estimates_estimate_volume_positive"),
        sa.CheckConstraint("mass_kg > 0", name="ck_estimates_estimate_mass_positive"),
        sa.CheckConstraint(
            "estimated_cost >= 0", name="ck_estimates_estimate_cost_non_negative"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name="fk_estimates_created_by_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["inspection_id"],
            ["inspections.id"],
            name="fk_estimates_inspection_id_inspections",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["material_id"],
            ["materials.id"],
            name="fk_estimates_material_id_materials",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["measurement_id"],
            ["measurements.id"],
            name="fk_estimates_measurement_id_measurements",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["pothole_id"],
            ["potholes.id"],
            name="fk_estimates_pothole_id_potholes",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_estimates"),
    )
    op.create_index("ix_estimates_inspection_id", "estimates", ["inspection_id"], unique=False)
    op.create_index("ix_estimates_pothole_id", "estimates", ["pothole_id"], unique=False)
    op.create_index("ix_estimates_measurement_id", "estimates", ["measurement_id"], unique=False)
    op.create_index("ix_estimates_material_id", "estimates", ["material_id"], unique=False)
    op.create_index("ix_estimates_created_by_id", "estimates", ["created_by_id"], unique=False)

    # 11. reports
    op.create_table(
        "reports",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("project_id", GUID(), nullable=True),
        sa.Column("inspection_id", GUID(), nullable=True),
        sa.Column("created_by_id", GUID(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("report_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("summary_markdown", sa.Text(), nullable=True),
        sa.Column("ai_narrative", sa.Text(), nullable=True),
        sa.Column("totals_json", JSONDict(), nullable=True),
        sa.Column("export_storage_key", sa.String(length=512), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name="fk_reports_created_by_id_users",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["inspection_id"],
            ["inspections.id"],
            name="fk_reports_inspection_id_inspections",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_reports_project_id_projects",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reports"),
    )
    op.create_index("ix_reports_project_id", "reports", ["project_id"], unique=False)
    op.create_index("ix_reports_inspection_id", "reports", ["inspection_id"], unique=False)
    op.create_index("ix_reports_created_by_id", "reports", ["created_by_id"], unique=False)
    op.create_index("ix_reports_status", "reports", ["status"], unique=False)

    # 12. knowledge_documents
    op.create_table(
        "knowledge_documents",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("project_id", GUID(), nullable=True),
        sa.Column("uploaded_by_id", GUID(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("document_type", sa.String(length=50), nullable=False),
        sa.Column("source_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("jurisdiction", sa.String(length=120), nullable=True),
        sa.Column("ingestion_status", sa.String(length=32), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False),
        sa.Column("metadata_json", JSONDict(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "chunk_count >= 0",
            name="ck_knowledge_documents_chunk_count_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_knowledge_documents_project_id_projects",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_id"],
            ["users.id"],
            name="fk_knowledge_documents_uploaded_by_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_knowledge_documents"),
    )
    op.create_index(
        "ix_knowledge_documents_project_id", "knowledge_documents", ["project_id"], unique=False
    )
    op.create_index(
        "ix_knowledge_documents_uploaded_by_id",
        "knowledge_documents",
        ["uploaded_by_id"],
        unique=False,
    )
    op.create_index(
        "ix_knowledge_documents_document_type",
        "knowledge_documents",
        ["document_type"],
        unique=False,
    )
    op.create_index(
        "ix_knowledge_documents_ingestion_status",
        "knowledge_documents",
        ["ingestion_status"],
        unique=False,
    )

    # 13. document_chunks
    op.create_table(
        "document_chunks",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("document_id", GUID(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("embedding_model", sa.String(length=100), nullable=True),
        sa.Column("embedding_dimensions", sa.Integer(), nullable=True),
        sa.Column("embedding_json", EmbeddingVector(768), nullable=True),
        sa.Column("metadata_json", JSONDict(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("chunk_index >= 0", name="ck_document_chunks_chunk_index_non_negative"),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["knowledge_documents.id"],
            name="fk_document_chunks_document_id_knowledge_documents",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_document_chunks"),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_document_chunks_doc_idx"),
    )
    op.create_index(
        "ix_document_chunks_document_id", "document_chunks", ["document_id"], unique=False
    )

    # Optional PostgreSQL extensions (PostGIS + pgvector) — never assumed installed
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        available = {
            row[0]
            for row in bind.execute(
                sa.text(
                    "SELECT name FROM pg_available_extensions "
                    "WHERE name IN ('postgis', 'vector')"
                )
            ).fetchall()
        }
        if "postgis" in available:
            op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
            op.execute(
                "ALTER TABLE roads ADD COLUMN IF NOT EXISTS route_geom geometry(LineString, 4326)"
            )
            op.execute(
                "ALTER TABLE inspections ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326)"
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
                "CREATE INDEX IF NOT EXISTS ix_potholes_geom ON potholes USING gist (geom)"
            )
        if "vector" in available:
            op.execute("CREATE EXTENSION IF NOT EXISTS vector")
            op.execute(
                "ALTER TABLE document_chunks "
                "ADD COLUMN IF NOT EXISTS embedding_vector vector(768)"
            )
            op.execute(
                "CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_vector "
                "ON document_chunks USING hnsw (embedding_vector vector_cosine_ops)"
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding_vector")
        op.execute("ALTER TABLE document_chunks DROP COLUMN IF EXISTS embedding_vector")
        op.execute("DROP INDEX IF EXISTS ix_potholes_geom")
        op.execute("DROP INDEX IF EXISTS ix_inspections_geom")
        op.execute("DROP INDEX IF EXISTS ix_roads_route_geom")
        op.execute("ALTER TABLE potholes DROP COLUMN IF EXISTS geom")
        op.execute("ALTER TABLE inspections DROP COLUMN IF EXISTS geom")
        op.execute("ALTER TABLE roads DROP COLUMN IF EXISTS route_geom")

    op.drop_table("document_chunks")
    op.drop_table("knowledge_documents")
    op.drop_table("reports")
    op.drop_table("estimates")
    op.drop_table("material_prices")
    op.drop_table("materials")
    op.drop_table("measurements")
    op.drop_table("potholes")
    op.drop_table("inspection_images")
    op.drop_table("inspections")
    op.drop_table("roads")
    op.drop_table("projects")
    op.drop_table("users")
