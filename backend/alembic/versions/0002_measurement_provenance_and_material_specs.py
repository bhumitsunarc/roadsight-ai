"""Add measurement provenance columns and enhanced material specifications & pricing.

Revision ID: 0002_meas_prov_mat_specs
Revises: 0001_initial_schema
Create Date: 2026-12-10 19:10:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.db.types import GUID, JSONDict

revision: str = "0002_meas_prov_mat_specs"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. materials
    with op.batch_alter_table("materials") as batch_op:
        batch_op.add_column(
            sa.Column("material_type", sa.String(length=64), server_default="standard", nullable=False)
        )
        batch_op.add_column(sa.Column("loose_density_kg_m3", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("application_rate_kg_m2", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("specification_reference", sa.String(length=200), nullable=True))

    # 2. material_prices
    with op.batch_alter_table("material_prices") as batch_op:
        batch_op.add_column(sa.Column("project_id", GUID(), nullable=True))
        batch_op.add_column(sa.Column("price_source", sa.String(length=150), nullable=True))
        batch_op.add_column(
            sa.Column("is_indicative", sa.Boolean(), server_default=sa.true(), nullable=False)
        )
        batch_op.create_index("ix_material_prices_project_id", ["project_id"])
        batch_op.create_foreign_key(
            "fk_material_prices_project_id_projects",
            "projects",
            ["project_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # 3. measurements
    with op.batch_alter_table("measurements") as batch_op:
        batch_op.add_column(
            sa.Column("measurement_source", sa.String(length=64), server_default="manual", nullable=False)
        )
        batch_op.add_column(sa.Column("calibration_method", sa.String(length=64), nullable=True))
        batch_op.add_column(
            sa.Column("reference_object_label", sa.String(length=120), nullable=True)
        )
        batch_op.add_column(
            sa.Column("is_manually_verified", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
        batch_op.add_column(sa.Column("assumptions_json", JSONDict(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("measurements") as batch_op:
        batch_op.drop_column("assumptions_json")
        batch_op.drop_column("is_manually_verified")
        batch_op.drop_column("reference_object_label")
        batch_op.drop_column("calibration_method")
        batch_op.drop_column("measurement_source")

    with op.batch_alter_table("material_prices") as batch_op:
        batch_op.drop_constraint("fk_material_prices_project_id_projects", type_="foreignkey")
        batch_op.drop_index("ix_material_prices_project_id")
        batch_op.drop_column("is_indicative")
        batch_op.drop_column("price_source")
        batch_op.drop_column("project_id")

    with op.batch_alter_table("materials") as batch_op:
        batch_op.drop_column("specification_reference")
        batch_op.drop_column("application_rate_kg_m2")
        batch_op.drop_column("loose_density_kg_m3")
        batch_op.drop_column("material_type")
