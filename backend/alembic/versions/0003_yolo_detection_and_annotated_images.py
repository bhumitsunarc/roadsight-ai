"""Add YOLO detection status, annotated image key, and pothole instance index columns.

Revision ID: 0003_yolo_det_seg
Revises: 0002_meas_prov_mat_specs
Create Date: 2026-12-10 22:20:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_yolo_det_seg"
down_revision: str | Sequence[str] | None = "0002_meas_prov_mat_specs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("inspection_images") as batch_op:
        batch_op.add_column(
            sa.Column("annotated_storage_key", sa.String(length=512), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "detection_status",
                sa.String(length=32),
                server_default="pending",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("detection_error", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("cv_model_name", sa.String(length=120), nullable=True)
        )
        batch_op.add_column(sa.Column("inference_time_ms", sa.Float(), nullable=True))
        batch_op.add_column(
            sa.Column("detected_count", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.add_column(
            sa.Column("last_detected_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.create_index("ix_inspection_images_detection_status", ["detection_status"])

    with op.batch_alter_table("potholes") as batch_op:
        batch_op.add_column(sa.Column("detection_index", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("potholes") as batch_op:
        batch_op.drop_column("detection_index")

    with op.batch_alter_table("inspection_images") as batch_op:
        batch_op.drop_index("ix_inspection_images_detection_status")
        batch_op.drop_column("last_detected_at")
        batch_op.drop_column("detected_count")
        batch_op.drop_column("inference_time_ms")
        batch_op.drop_column("cv_model_name")
        batch_op.drop_column("detection_error")
        batch_op.drop_column("detection_status")
        batch_op.drop_column("annotated_storage_key")
