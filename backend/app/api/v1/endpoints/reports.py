"""Report CRUD endpoints."""

from __future__ import annotations

import contextlib
import uuid

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.models.inspection_image import InspectionImage
from app.models.pothole import Pothole
from app.models.report import Report
from app.schemas.common import IDResponse, ListResponse, orm_to_dict

router = APIRouter(prefix="/reports", tags=["Reports"])


def _serialize_report_with_annotations(
    report: Report,
    *,
    image_by_id: dict[uuid.UUID, InspectionImage],
    annotated_by_inspection: dict[uuid.UUID, InspectionImage],
    annotated_by_sha: dict[str, InspectionImage],
    potholes_by_image: dict[uuid.UUID, list[Pothole]],
) -> dict[str, object]:
    data = orm_to_dict(report)
    totals = dict(data.get("totals_json") or {})
    if not totals.get("annotated_image_url"):
        matched_img: InspectionImage | None = None
        if report.inspection_id is not None:
            matched_img = annotated_by_inspection.get(report.inspection_id)
        if matched_img is None and isinstance(totals.get("image_id"), str):
            try:
                orig_img = image_by_id.get(uuid.UUID(totals["image_id"]))
                if orig_img is not None:
                    matched_img = (
                        orig_img
                        if orig_img.annotated_storage_key
                        else annotated_by_sha.get(orig_img.sha256_checksum)
                    )
            except ValueError:
                matched_img = None
        if matched_img is not None and matched_img.annotated_storage_key:
            totals["annotated_image_url"] = (
                f"/api/v1/inspections/images/{matched_img.id}/annotated"
            )
            if not totals.get("yolo_detections"):
                yolo_rows = potholes_by_image.get(matched_img.id, [])
                totals["yolo_detections"] = [
                    {
                        "pothole_id": str(p.id),
                        "index": p.detection_index if p.detection_index is not None else idx + 1,
                        "label": p.label,
                        "severity": p.severity,
                        "confidence_score": p.confidence_score,
                        "detection_source": p.detection_source,
                        "bbox_json": p.bbox_json,
                        "segmentation_polygon_json": p.segmentation_polygon_json,
                        "has_mask": bool(p.segmentation_polygon_json),
                    }
                    for idx, p in enumerate(yolo_rows)
                ]
    data["totals_json"] = totals if totals else data.get("totals_json")
    return data


class ReportCreateRequest(BaseModel):
    """Payload to create an inspection or repair planning report."""

    title: str = Field(
        default="Inspection Summary Report", min_length=1, max_length=200
    )
    project_id: uuid.UUID | None = None
    inspection_id: uuid.UUID | None = None
    report_type: str = Field(default="inspection_summary", max_length=50)
    status: str = Field(default="draft", max_length=32)
    summary_markdown: str | None = None


@router.get(
    "",
    response_model=ListResponse,
    summary="List reports with pagination",
)
def list_reports(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db_session),
) -> ListResponse:
    """List reports with pagination."""
    query = select(Report)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Report.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    inspection_ids = [r.inspection_id for r in rows if r.inspection_id is not None]
    report_image_ids: list[uuid.UUID] = []
    for r in rows:
        raw_img_id = (
            r.totals_json.get("image_id") if isinstance(r.totals_json, dict) else None
        )
        if isinstance(raw_img_id, str):
            with contextlib.suppress(ValueError):
                report_image_ids.append(uuid.UUID(raw_img_id))

    image_by_id: dict[uuid.UUID, InspectionImage] = {}
    annotated_by_inspection: dict[uuid.UUID, InspectionImage] = {}
    annotated_by_sha: dict[str, InspectionImage] = {}
    potholes_by_image: dict[uuid.UUID, list[Pothole]] = {}

    if report_image_ids:
        for img in db.scalars(
            select(InspectionImage).where(InspectionImage.id.in_(report_image_ids))
        ).all():
            image_by_id[img.id] = img

    if inspection_ids:
        for img in db.scalars(
            select(InspectionImage)
            .where(
                InspectionImage.inspection_id.in_(inspection_ids),
                InspectionImage.annotated_storage_key.is_not(None),
            )
            .order_by(InspectionImage.last_detected_at.desc())
        ).all():
            annotated_by_inspection.setdefault(img.inspection_id, img)

    missing_shas = [
        img.sha256_checksum
        for img in image_by_id.values()
        if not img.annotated_storage_key and img.sha256_checksum
    ]
    if missing_shas:
        for img in db.scalars(
            select(InspectionImage)
            .where(
                InspectionImage.sha256_checksum.in_(missing_shas),
                InspectionImage.annotated_storage_key.is_not(None),
            )
            .order_by(InspectionImage.last_detected_at.desc())
        ).all():
            annotated_by_sha.setdefault(img.sha256_checksum, img)

    target_img_ids = list(
        {
            *(img.id for img in annotated_by_inspection.values()),
            *(img.id for img in annotated_by_sha.values()),
        }
    )
    if target_img_ids:
        for p in db.scalars(
            select(Pothole)
            .where(
                Pothole.image_id.in_(target_img_ids),
                Pothole.detection_source.like("yolo%"),
            )
            .order_by(Pothole.detection_index.asc(), Pothole.created_at.asc())
        ).all():
            if p.image_id is not None:
                potholes_by_image.setdefault(p.image_id, []).append(p)

    return ListResponse(
        items=[
            _serialize_report_with_annotations(
                r,
                image_by_id=image_by_id,
                annotated_by_inspection=annotated_by_inspection,
                annotated_by_sha=annotated_by_sha,
                potholes_by_image=potholes_by_image,
            )
            for r in rows
        ],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new report record",
)
def create_report(
    payload: ReportCreateRequest = Body(default_factory=ReportCreateRequest),
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new report record."""
    report = Report(
        project_id=payload.project_id,
        inspection_id=payload.inspection_id,
        title=payload.title,
        report_type=payload.report_type,
        status=payload.status,
        summary_markdown=payload.summary_markdown,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return IDResponse(id=str(report.id))
