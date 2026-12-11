"""Inspection CRUD and multipart media upload endpoints."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import (
    get_app_settings,
    get_db_session,
    get_estimation_engine,
    get_rag_pipeline,
    get_storage,
    get_vision_service,
    get_yolo_service,
)
from app.api.v1.endpoints.materials import load_db_material_specs
from app.core.auth import AuthenticatedActor, assert_project_access, get_current_actor
from app.core.config import Settings
from app.core.constants import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_MEDIA_EXTENSIONS,
    ALLOWED_MEDIA_MIME_TYPES,
    EXTENSION_TO_CANONICAL_MIME,
    MATERIAL_PRESETS,
    UPLOAD_STREAM_CHUNK_BYTES,
)
from app.core.exceptions import (
    BadRequestError,
    NotFoundError,
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
)
from app.core.logging import get_logger
from app.models.estimate import Estimate
from app.models.inspection import Inspection
from app.models.inspection_image import InspectionImage
from app.models.material import Material
from app.models.measurement import Measurement
from app.models.pothole import Pothole
from app.models.project import Project
from app.models.report import Report
from app.models.road import Road
from app.schemas.inspection import (
    AnalyzedMaterialItem,
    AnalyzedMeasurementSummary,
    CaptureSource,
    DetectedPotholeItem,
    ImageDetectionRequest,
    ImageDetectionResponse,
    InspectionCreateRequest,
    InspectionDetailResponse,
    InspectionImageRead,
    InspectionListResponse,
    InspectionStatus,
    InspectionSummary,
    InspectionUploadResponse,
    MediaType,
    PotholeAnalysisBreakdownItem,
    PotholeImageAnalysisResponse,
    PotholeSummary,
)
from app.services.ai import VisionAnalysisService
from app.services.cv import (
    CVWeightsInvalidError,
    CVWeightsMissingError,
    YOLOPipelineRunResult,
    YOLOPotholeService,
)
from app.services.cv.preprocessing import preprocess_road_image
from app.services.cv.renderer import DetectedVisualInstance, render_annotated_image
from app.services.estimation import MaterialEstimationEngine
from app.services.estimation.recommender import (
    RepairUrgency,
    RoadSurfaceType,
    SurfaceCondition,
    TrafficLevel,
    WeatherCondition,
)
from app.services.estimation.workflow import evaluate_measurement_and_materials
from app.services.geospatial import (
    derive_pothole_gps,
    extract_gps_from_image_bytes,
    make_postgis_point_expr,
    point_geojson,
    resolve_inspection_gps,
    validate_coordinates,
)
from app.services.rag import RAGPipeline
from app.services.rag.knowledge_retrieval import retrieve_relevant_knowledge
from app.storage import StorageBackend

logger = get_logger("app.api.v1.inspections")

router = APIRouter(prefix="/inspections", tags=["Inspections"])


def _has_valid_magic_bytes(header: bytes, canonical_ext: str) -> bool:
    """Verify basic file header signatures to reject spoofed executables or mismatched files."""
    if not header:
        return False
    if header.startswith((b"MZ", b"\x7fELF", b"#!")):
        return False
    if canonical_ext == ".jpg":
        return header.startswith(b"\xff\xd8\xff")
    if canonical_ext == ".png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if canonical_ext == ".webp":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
    if canonical_ext == ".mp4":
        return len(header) >= 8 and header[4:8] == b"ftyp"
    if canonical_ext == ".mov":
        return len(header) >= 8 and header[4:8] in {
            b"ftyp",
            b"moov",
            b"wide",
            b"free",
            b"mdat",
            b"skip",
        }
    if canonical_ext == ".webm":
        return header.startswith(b"\x1a\x45\xdf\xa3")
    return False


def _validate_upload_metadata(
    filename: str | None,
    content_type: str | None,
) -> tuple[str, MediaType, str, str]:
    """Validate file extension and MIME type before streaming upload bytes."""
    clean_name = Path(filename or "").name
    ext = Path(clean_name).suffix.lower()
    if not ext or ext not in ALLOWED_MEDIA_EXTENSIONS:
        raise UnsupportedMediaTypeError(
            f"Unsupported file extension '{ext or '(none)'}'. Allowed extensions: "
            f"{', '.join(sorted(ALLOWED_MEDIA_EXTENSIONS))}.",
            details={"filename": clean_name, "extension": ext},
        )

    normalized_mime = (content_type or "").split(";")[0].strip().lower()
    if normalized_mime not in ALLOWED_MEDIA_MIME_TYPES:
        raise UnsupportedMediaTypeError(
            f"Unsupported MIME type '{normalized_mime or '(none)'}'. Allowed types: "
            f"{', '.join(sorted(ALLOWED_MEDIA_MIME_TYPES))}.",
            details={"filename": clean_name, "mime_type": normalized_mime},
        )

    expected_mime = EXTENSION_TO_CANONICAL_MIME[ext]
    if normalized_mime != expected_mime:
        raise UnsupportedMediaTypeError(
            f"File extension '{ext}' does not match MIME type '{normalized_mime}' "
            f"(expected '{expected_mime}').",
            details={
                "filename": clean_name,
                "extension": ext,
                "mime_type": normalized_mime,
                "expected_mime_type": expected_mime,
            },
        )

    media_type: MediaType = "image" if ext in ALLOWED_IMAGE_EXTENSIONS else "video"
    canonical_ext = ALLOWED_MEDIA_MIME_TYPES[expected_mime]
    return clean_name, media_type, expected_mime, canonical_ext


def _build_inspection_detail(
    inspection: Inspection,
    *,
    storage: StorageBackend,
    estimate_count: int,
) -> InspectionDetailResponse:
    images = [
        InspectionImageRead(
            id=img.id,
            inspection_id=img.inspection_id,
            media_type="video" if img.media_type == "video" else "image",
            original_filename=img.original_filename,
            mime_type=img.mime_type,
            file_size_bytes=img.file_size_bytes,
            sha256_checksum=img.sha256_checksum,
            storage_backend=img.storage_backend,
            storage_key=img.storage_key,
            download_url_hint=f"/api/v1/inspections/images/{img.id}/content",
            width_px=img.width_px,
            height_px=img.height_px,
            duration_seconds=img.duration_seconds,
            latitude=img.latitude,
            longitude=img.longitude,
            gps_source=img.gps_source,
            gps_accuracy_m=img.gps_accuracy_m,
            captured_at=img.captured_at,
            calibration_status=img.calibration_status,
            annotated_image_url=(
                f"/api/v1/inspections/images/{img.id}/annotated"
                if img.annotated_storage_key
                else None
            ),
            detection_status=img.detection_status,
            detection_error=img.detection_error,
            cv_model_name=img.cv_model_name,
            inference_time_ms=img.inference_time_ms,
            detected_count=img.detected_count,
            last_detected_at=img.last_detected_at,
            created_at=img.created_at,
        )
        for img in inspection.images
    ]
    potholes = [PotholeSummary.model_validate(p) for p in inspection.potholes]
    return InspectionDetailResponse(
        id=inspection.id,
        project_id=inspection.project_id,
        road_id=inspection.road_id,
        created_by_id=inspection.created_by_id,
        title=inspection.title,
        description=inspection.description,
        road_name_snapshot=inspection.road_name_snapshot,
        inspector_name=inspection.inspector_name,
        status=inspection.status,
        capture_source=inspection.capture_source,
        latitude=inspection.latitude,
        longitude=inspection.longitude,
        gps_source=inspection.gps_source,
        gps_accuracy_m=inspection.gps_accuracy_m,
        geometry_geojson=inspection.geometry_geojson,
        weather_conditions=inspection.weather_conditions,
        captured_at=inspection.captured_at,
        metadata_json=inspection.metadata_json or {},
        images=images,
        potholes=potholes,
        pothole_count=len(potholes),
        estimate_count=estimate_count,
        created_at=inspection.created_at,
        updated_at=inspection.updated_at,
    )


@router.get(
    "",
    response_model=InspectionListResponse,
    summary="List road inspections with pagination and filters",
)
def list_inspections(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status_filter: InspectionStatus | None = Query(default=None, alias="status"),
    road_id: uuid.UUID | None = Query(default=None),
    project_id: uuid.UUID | None = Query(default=None),
    search: str | None = Query(default=None, max_length=200),
    db: Session = Depends(get_db_session),
) -> InspectionListResponse:
    """Return paginated inspections matching optional status, road, project, and search filters."""
    filters = []
    if status_filter is not None:
        filters.append(Inspection.status == status_filter)
    if road_id is not None:
        filters.append(Inspection.road_id == road_id)
    if project_id is not None:
        filters.append(Inspection.project_id == project_id)
    if search is not None and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Inspection.title.ilike(pattern),
                Inspection.road_name_snapshot.ilike(pattern),
            )
        )

    total = db.scalar(select(func.count(Inspection.id)).where(*filters)) or 0
    rows = db.scalars(
        select(Inspection)
        .where(*filters)
        .order_by(Inspection.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    inspection_ids = [row.id for row in rows]
    image_counts: dict[uuid.UUID, int] = {}
    pothole_counts: dict[uuid.UUID, int] = {}

    if inspection_ids:
        image_count_rows = db.execute(
            select(InspectionImage.inspection_id, func.count(InspectionImage.id))
            .where(InspectionImage.inspection_id.in_(inspection_ids))
            .group_by(InspectionImage.inspection_id)
        ).all()
        image_counts = {row_id: int(count) for row_id, count in image_count_rows}

        pothole_count_rows = db.execute(
            select(Pothole.inspection_id, func.count(Pothole.id))
            .where(Pothole.inspection_id.in_(inspection_ids))
            .group_by(Pothole.inspection_id)
        ).all()
        pothole_counts = {row_id: int(count) for row_id, count in pothole_count_rows}

    items = [
        InspectionSummary(
            id=row.id,
            title=row.title,
            road_id=row.road_id,
            project_id=row.project_id,
            road_name_snapshot=row.road_name_snapshot,
            inspector_name=row.inspector_name,
            status=row.status,
            capture_source=row.capture_source,
            captured_at=row.captured_at,
            latitude=row.latitude,
            longitude=row.longitude,
            gps_source=row.gps_source,
            gps_accuracy_m=row.gps_accuracy_m,
            image_count=image_counts.get(row.id, 0),
            pothole_count=pothole_counts.get(row.id, 0),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return InspectionListResponse(
        items=items,
        total=int(total),
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post(
    "",
    response_model=InspectionDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new road inspection record",
)
def create_inspection(
    payload: InspectionCreateRequest,
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    actor: AuthenticatedActor = Depends(get_current_actor),
) -> InspectionDetailResponse:
    """Create a road inspection record after verifying optional project/road foreign keys."""
    if payload.project_id is not None:
        if db.get(Project, payload.project_id) is None:
            raise NotFoundError(
                f"Project '{payload.project_id}' was not found.",
                details={"project_id": str(payload.project_id)},
            )
        assert_project_access(db, actor, payload.project_id)
    if payload.road_id is not None and db.get(Road, payload.road_id) is None:
        raise NotFoundError(
            f"Road '{payload.road_id}' was not found.",
            details={"road_id": str(payload.road_id)},
        )

    lat, lng, gps_src, gps_acc = resolve_inspection_gps(
        latitude=payload.latitude,
        longitude=payload.longitude,
        gps_source=payload.gps_source,
        gps_accuracy_m=payload.gps_accuracy_m,
    )

    inspection = Inspection(
        project_id=payload.project_id,
        road_id=payload.road_id,
        created_by_id=actor.user_id,
        title=payload.title,
        description=payload.description,
        road_name_snapshot=payload.road_name_snapshot,
        inspector_name=payload.inspector_name,
        status="pending",
        capture_source=payload.capture_source,
        latitude=lat,
        longitude=lng,
        gps_source=gps_src,
        gps_accuracy_m=gps_acc,
        geometry_geojson=point_geojson(lat, lng) if lat is not None and lng is not None else None,
        geom=make_postgis_point_expr(db, lat, lng) if lat is not None and lng is not None else None,
        captured_at=payload.captured_at,
        weather_conditions=payload.weather_conditions,
        metadata_json=payload.metadata_json,
    )
    db.add(inspection)
    db.commit()
    db.refresh(inspection)

    loaded = db.scalar(
        select(Inspection)
        .options(selectinload(Inspection.images), selectinload(Inspection.potholes))
        .where(Inspection.id == inspection.id)
    )
    assert loaded is not None
    return _build_inspection_detail(loaded, storage=storage, estimate_count=0)


@router.post(
    "/upload",
    response_model=InspectionUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload road inspection image or video",
)
def upload_inspection_media(
    file: UploadFile = File(...),
    inspection_id: uuid.UUID | None = Form(default=None),
    project_id: uuid.UUID | None = Form(default=None),
    road_id: uuid.UUID | None = Form(default=None),
    title: str | None = Form(default=None),
    road_name_snapshot: str | None = Form(default=None),
    latitude: float | None = Form(default=None, ge=-90.0, le=90.0),
    longitude: float | None = Form(default=None, ge=-180.0, le=180.0),
    gps_source: str | None = Form(default=None),
    gps_accuracy_m: float | None = Form(default=None, ge=0.0),
    capture_source: CaptureSource = Form(default="manual_upload"),
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
    actor: AuthenticatedActor = Depends(get_current_actor),
) -> InspectionUploadResponse:
    """Validate, stream-read, store media to StorageBackend, and persist InspectionImage."""
    validate_coordinates(latitude, longitude, gps_accuracy_m)
    assert_project_access(db, actor, project_id)
    if project_id is not None and db.get(Project, project_id) is None:
        raise NotFoundError(f"Project '{project_id}' was not found.")
    if road_id is not None and db.get(Road, road_id) is None:
        raise NotFoundError(f"Road '{road_id}' was not found.")

    clean_filename, media_type, canonical_mime, canonical_ext = _validate_upload_metadata(
        file.filename,
        file.content_type,
    )

    existing_inspection: Inspection | None = None
    if inspection_id is not None:
        existing_inspection = db.get(Inspection, inspection_id)
        if existing_inspection is None:
            raise NotFoundError(
                f"Inspection '{inspection_id}' was not found.",
                details={"inspection_id": str(inspection_id)},
            )

    max_bytes = settings.max_upload_size_bytes
    chunks: list[bytes] = []
    total_bytes = 0
    while True:
        chunk = file.file.read(UPLOAD_STREAM_CHUNK_BYTES)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            raise PayloadTooLargeError(
                f"Uploaded file exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
                details={
                    "max_upload_mb": settings.MAX_UPLOAD_SIZE_MB,
                    "max_upload_bytes": max_bytes,
                },
            )
        chunks.append(chunk)

    if total_bytes == 0:
        raise BadRequestError(
            "Uploaded file must not be empty (0 bytes).",
            details={"filename": clean_filename},
        )

    payload_bytes = b"".join(chunks)
    if not _has_valid_magic_bytes(payload_bytes[:16], canonical_ext):
        raise UnsupportedMediaTypeError(
            f"Uploaded file contents do not match declared {canonical_mime} format.",
            details={"filename": clean_filename, "mime_type": canonical_mime},
        )

    target_inspection_id = (
        existing_inspection.id if existing_inspection is not None else uuid.uuid4()
    )
    storage_key = f"inspections/{target_inspection_id}/{uuid.uuid4()}{canonical_ext}"

    stored_meta = storage.save_file(
        payload_bytes,
        storage_key,
        mime_type=canonical_mime,
    )
    exif_meta = extract_gps_from_image_bytes(payload_bytes) if media_type == "image" else {}
    resolved_lat, resolved_lng, resolved_gps_src, resolved_gps_acc = resolve_inspection_gps(
        latitude=latitude,
        longitude=longitude,
        gps_source=gps_source
        or ("video_telemetry" if media_type == "video" and latitude is not None else None),
        gps_accuracy_m=gps_accuracy_m,
        exif_metadata=exif_meta,
    )

    try:
        if existing_inspection is None:
            cleaned_title = (title or "").strip()
            if not cleaned_title:
                stem = Path(clean_filename).stem.strip() or "Road Inspection"
                cleaned_title = f"Inspection - {stem}"
            if len(cleaned_title) < 3:
                cleaned_title = f"Inspection {cleaned_title}"
            inspection_row = Inspection(
                id=target_inspection_id,
                project_id=project_id,
                road_id=road_id,
                created_by_id=actor.user_id,
                title=cleaned_title[:200],
                road_name_snapshot=road_name_snapshot.strip()[:200]
                if road_name_snapshot and road_name_snapshot.strip()
                else None,
                status="uploaded",
                capture_source=capture_source,
                latitude=resolved_lat,
                longitude=resolved_lng,
                gps_source=resolved_gps_src,
                gps_accuracy_m=resolved_gps_acc,
                geometry_geojson=(
                    point_geojson(resolved_lat, resolved_lng)
                    if resolved_lat is not None and resolved_lng is not None
                    else None
                ),
                geom=(
                    make_postgis_point_expr(db, resolved_lat, resolved_lng)
                    if resolved_lat is not None and resolved_lng is not None
                    else None
                ),
            )
            db.add(inspection_row)
            db.flush()
        else:
            if existing_inspection.status == "pending":
                existing_inspection.status = "uploaded"
            if (
                existing_inspection.latitude is None
                and resolved_lat is not None
                and resolved_lng is not None
            ):
                existing_inspection.latitude = resolved_lat
                existing_inspection.longitude = resolved_lng
                existing_inspection.gps_source = resolved_gps_src
                existing_inspection.gps_accuracy_m = resolved_gps_acc
                existing_inspection.geometry_geojson = point_geojson(resolved_lat, resolved_lng)
                existing_inspection.geom = make_postgis_point_expr(db, resolved_lat, resolved_lng)

        image_row = InspectionImage(
            inspection_id=target_inspection_id,
            media_type=media_type,
            original_filename=clean_filename[:255] or f"upload{canonical_ext}",
            mime_type=canonical_mime,
            file_size_bytes=stored_meta.size_bytes,
            sha256_checksum=stored_meta.sha256_checksum,
            storage_backend=stored_meta.backend,
            storage_key=stored_meta.storage_key,
            latitude=resolved_lat,
            longitude=resolved_lng,
            gps_source=resolved_gps_src,
            gps_accuracy_m=resolved_gps_acc,
            geom=(
                make_postgis_point_expr(db, resolved_lat, resolved_lng)
                if resolved_lat is not None and resolved_lng is not None
                else None
            ),
            exif_metadata=exif_meta or None,
            calibration_status="uncalibrated",
        )
        db.add(image_row)
        db.commit()
        db.refresh(image_row)
    except Exception:
        db.rollback()
        try:
            storage.delete_file(stored_meta.storage_key)
        except Exception as cleanup_exc:
            logger.warning(
                "Failed to roll back stored object '%s' after DB error: %s",
                stored_meta.storage_key,
                cleanup_exc,
            )
        raise

    return InspectionUploadResponse(
        inspection_id=target_inspection_id,
        image_id=image_row.id,
        media_type=media_type,
        original_filename=image_row.original_filename,
        mime_type=image_row.mime_type,
        file_size_bytes=image_row.file_size_bytes,
        sha256_checksum=image_row.sha256_checksum,
        storage_backend=image_row.storage_backend,
        storage_key=image_row.storage_key,
        status="uploaded",
        cv_pipeline_status="not_integrated",
        latitude=image_row.latitude,
        longitude=image_row.longitude,
        gps_source=image_row.gps_source,
        gps_accuracy_m=image_row.gps_accuracy_m,
    )


def _read_validated_upload(
    file: UploadFile,
    settings: Settings,
    *,
    images_only: bool = False,
) -> tuple[str, MediaType, str, str, bytes]:
    clean_filename, media_type, canonical_mime, canonical_ext = _validate_upload_metadata(
        file.filename,
        file.content_type,
    )
    if images_only and media_type != "image":
        raise UnsupportedMediaTypeError(
            "Only road photograph images (.jpg, .jpeg, .png, .webp) are supported for analysis.",
            details={"filename": clean_filename, "media_type": media_type},
        )

    max_bytes = settings.max_upload_size_bytes
    chunks: list[bytes] = []
    total_bytes = 0
    while True:
        chunk = file.file.read(UPLOAD_STREAM_CHUNK_BYTES)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            raise PayloadTooLargeError(
                f"Uploaded file exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
                details={
                    "max_upload_mb": settings.MAX_UPLOAD_SIZE_MB,
                    "max_upload_bytes": max_bytes,
                },
            )
        chunks.append(chunk)

    if total_bytes == 0:
        raise BadRequestError(
            "Uploaded file must not be empty (0 bytes).",
            details={"filename": clean_filename},
        )

    payload_bytes = b"".join(chunks)
    if not _has_valid_magic_bytes(payload_bytes[:16], canonical_ext):
        raise UnsupportedMediaTypeError(
            f"Uploaded file contents do not match declared {canonical_mime} format.",
            details={"filename": clean_filename, "mime_type": canonical_mime},
        )

    return clean_filename, media_type, canonical_mime, canonical_ext, payload_bytes


@router.get(
    "/images/{image_id}/content",
    summary="Serve stored road inspection image content",
)
def get_inspection_image_content(
    image_id: uuid.UUID,
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    """Read uploaded image/media bytes from StorageBackend for browser rendering."""
    image_row = db.get(InspectionImage, image_id)
    if image_row is None:
        raise NotFoundError(
            f"Inspection image '{image_id}' was not found.",
            details={"image_id": str(image_id)},
        )

    try:
        raw_bytes = storage.get_file(image_row.storage_key)
    except FileNotFoundError as exc:
        raise NotFoundError(
            f"Stored file for image '{image_id}' was not found.",
            details={"image_id": str(image_id)},
        ) from exc

    return Response(
        content=raw_bytes,
        media_type=image_row.mime_type,
        headers={"Cache-Control": "public, max-age=3600"},
    )


def _serialize_detected_pothole(p: Pothole, *, fallback_index: int = 1) -> DetectedPotholeItem:
    return DetectedPotholeItem(
        pothole_id=p.id,
        index=p.detection_index if p.detection_index is not None else fallback_index,
        label=p.label,
        severity=p.severity,
        confidence_score=p.confidence_score,
        detection_source=p.detection_source,
        bbox_json=p.bbox_json,
        segmentation_polygon_json=p.segmentation_polygon_json,
        has_mask=bool(p.segmentation_polygon_json),
    )


def _build_image_detection_response(
    db: Session,
    image_row: InspectionImage,
    *,
    reused_existing: bool = False,
    device: str | None = None,
) -> ImageDetectionResponse:
    rows = db.scalars(
        select(Pothole)
        .where(
            Pothole.image_id == image_row.id,
            Pothole.detection_source.like("yolo%"),
        )
        .order_by(Pothole.detection_index.asc(), Pothole.created_at.asc())
    ).all()
    items = [
        _serialize_detected_pothole(row, fallback_index=idx + 1)
        for idx, row in enumerate(rows)
    ]
    return ImageDetectionResponse(
        inspection_id=image_row.inspection_id,
        image_id=image_row.id,
        detection_status=image_row.detection_status,
        error_message=image_row.detection_error,
        reused_existing=reused_existing,
        original_image_url=f"/api/v1/inspections/images/{image_row.id}/content",
        annotated_image_url=(
            f"/api/v1/inspections/images/{image_row.id}/annotated"
            if image_row.annotated_storage_key
            else None
        ),
        model_name=image_row.cv_model_name,
        device=device,
        inference_time_ms=image_row.inference_time_ms,
        image_width_px=image_row.width_px,
        image_height_px=image_row.height_px,
        detected_count=len(items) if items else image_row.detected_count,
        detections=items,
    )


@router.get(
    "/images/{image_id}/annotated",
    summary="Serve YOLO-annotated road inspection image PNG",
)
def get_annotated_inspection_image(
    image_id: uuid.UUID,
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
) -> Response:
    """Return the bounding-box & segmentation-mask annotated image generated by YOLO."""
    image_row = db.get(InspectionImage, image_id)
    if image_row is None or not image_row.annotated_storage_key:
        raise NotFoundError(
            f"Annotated detection image for '{image_id}' was not found.",
            details={"image_id": str(image_id)},
        )
    try:
        annotated_bytes = storage.get_file(image_row.annotated_storage_key)
    except FileNotFoundError as exc:
        raise NotFoundError(
            f"Stored annotated file for image '{image_id}' is missing.",
            details={"image_id": str(image_id)},
        ) from exc
    return Response(
        content=annotated_bytes,
        media_type="image/png",
        headers={"Cache-Control": "no-cache"},
    )


@router.get(
    "/images/{image_id}/detections",
    response_model=ImageDetectionResponse,
    summary="Retrieve YOLO pothole detection status and segmented defect results for an image",
)
def get_image_detections(
    image_id: uuid.UUID,
    db: Session = Depends(get_db_session),
) -> ImageDetectionResponse:
    """Return persisted detection status, error info, annotated image URL, and defects."""
    image_row = db.get(InspectionImage, image_id)
    if image_row is None:
        raise NotFoundError(
            f"Inspection image '{image_id}' was not found.",
            details={"image_id": str(image_id)},
        )
    return _build_image_detection_response(db, image_row, reused_existing=True)


@router.post(
    "/images/{image_id}/detect",
    response_model=ImageDetectionResponse,
    summary="Run Ultralytics YOLO pothole detection and segmentation on an uploaded image",
)
def detect_image_potholes(
    image_id: uuid.UUID,
    payload: ImageDetectionRequest | None = Body(default=None),
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    yolo_service: YOLOPotholeService = Depends(get_yolo_service),
) -> ImageDetectionResponse:
    """Run YOLO detection + segmentation on an uploaded InspectionImage cleanly & idempotently."""
    req = payload or ImageDetectionRequest()
    image_row = db.scalar(
        select(InspectionImage)
        .options(selectinload(InspectionImage.inspection))
        .where(InspectionImage.id == image_id)
    )
    if image_row is None:
        raise NotFoundError(
            f"Inspection image '{image_id}' was not found.",
            details={"image_id": str(image_id)},
        )
    if image_row.media_type != "image":
        raise UnsupportedMediaTypeError(
            "YOLO image detection endpoint supports static images only "
            "(video pipeline is separate).",
            details={"image_id": str(image_id), "media_type": image_row.media_type},
        )

    if image_row.detection_status == "completed" and not req.force_reprocess:
        return _build_image_detection_response(db, image_row, reused_existing=True)

    try:
        raw_bytes = storage.get_file(image_row.storage_key)
    except FileNotFoundError as exc:
        image_row.detection_status = "failed"
        image_row.detection_error = "Stored original image bytes were not found."
        db.commit()
        raise NotFoundError(
            f"Stored file for image '{image_id}' was not found.",
            details={"image_id": str(image_id)},
        ) from exc

    image_row.detection_status = "processing"
    image_row.detection_error = None
    db.flush()

    try:
        run = yolo_service.detect_and_segment(
            raw_bytes,
            confidence_threshold=req.confidence_threshold,
            iou_threshold=req.iou_threshold,
        )
    except CVWeightsMissingError as exc:
        image_row.detection_status = "weights_missing"
        image_row.detection_error = exc.message
        image_row.last_detected_at = datetime.now(UTC)
        db.commit()
        raise
    except (CVWeightsInvalidError, Exception) as exc:
        image_row.detection_status = "failed"
        image_row.detection_error = getattr(exc, "message", None) or str(exc)
        image_row.last_detected_at = datetime.now(UTC)
        db.commit()
        raise

    annotated_key = f"inspections/{image_row.inspection_id}/annotated/{image_row.id}.png"
    storage.save_file(run.annotated_image_bytes, annotated_key, mime_type="image/png")

    # Replace prior unverified YOLO detections; update verified rows in place to prevent duplicates
    existing_yolo = db.scalars(
        select(Pothole)
        .options(selectinload(Pothole.measurements))
        .where(
            Pothole.image_id == image_row.id,
            Pothole.detection_source.like("yolo%"),
        )
    ).all()
    preserved_by_index: dict[int, Pothole] = {}
    for prior in existing_yolo:
        has_verified_meas = any(m.is_manually_verified for m in prior.measurements)
        if has_verified_meas and prior.detection_index is not None:
            preserved_by_index[prior.detection_index] = prior
        elif not has_verified_meas:
            db.delete(prior)
    db.flush()

    inspection_road_id = (
        image_row.inspection.road_id if image_row.inspection is not None else None
    )
    det_source = f"yolo:{run.model_name}"[:64]
    for det in run.detections:
        existing_verified = preserved_by_index.get(det.index)
        if existing_verified is not None:
            existing_verified.confidence_score = det.confidence
            existing_verified.detection_source = det_source
            existing_verified.bbox_json = det.to_bbox_json()
            existing_verified.segmentation_polygon_json = det.to_segmentation_json()
            continue

        p_lat, p_lng, p_gps_src, p_gps_acc, p_gps_approx = derive_pothole_gps(
            pothole_lat=None,
            pothole_lng=None,
            pothole_source=None,
            pothole_accuracy_m=None,
            inspection_lat=image_row.latitude
            if image_row.latitude is not None
            else (image_row.inspection.latitude if image_row.inspection else None),
            inspection_lng=image_row.longitude
            if image_row.longitude is not None
            else (image_row.inspection.longitude if image_row.inspection else None),
            inspection_accuracy_m=image_row.gps_accuracy_m
            if image_row.gps_accuracy_m is not None
            else (image_row.inspection.gps_accuracy_m if image_row.inspection else None),
        )
        pothole_row = Pothole(
            inspection_id=image_row.inspection_id,
            image_id=image_row.id,
            road_id=inspection_road_id,
            label=det.label,
            severity=det.severity,
            confidence_score=det.confidence,
            detection_source=det_source,
            detection_index=det.index,
            bbox_json=det.to_bbox_json(),
            segmentation_polygon_json=det.to_segmentation_json(),
            latitude=p_lat,
            longitude=p_lng,
            gps_source=p_gps_src,
            gps_accuracy_m=p_gps_acc,
            gps_is_approximate=p_gps_approx,
            geometry_geojson=(
                point_geojson(p_lat, p_lng)
                if p_lat is not None and p_lng is not None
                else None
            ),
            geom=(
                make_postgis_point_expr(db, p_lat, p_lng)
                if p_lat is not None and p_lng is not None
                else None
            ),
            repair_status="open",
            notes=(
                f"Detected by {run.model_name} (#{det.index}, "
                f"{round(det.confidence * 100)}% conf, "
                f"{det.image_coverage_pct:.1f}% frame area)."
            ),
        )
        db.add(pothole_row)

    image_row.width_px = run.image_width_px
    image_row.height_px = run.image_height_px
    image_row.annotated_storage_key = annotated_key
    image_row.detection_status = "completed"
    image_row.detection_error = None
    image_row.cv_model_name = run.model_name
    image_row.inference_time_ms = run.inference_time_ms
    image_row.detected_count = len(run.detections)
    image_row.last_detected_at = datetime.now(UTC)
    if run.exif_metadata:
        image_row.exif_metadata = run.exif_metadata
    if image_row.inspection is not None:
        image_row.inspection.status = "completed"

    db.flush()
    det_resp = _build_image_detection_response(
        db,
        image_row,
        reused_existing=False,
        device=run.device,
    )

    linked_reports = db.scalars(
        select(Report).where(Report.inspection_id == image_row.inspection_id)
    ).all()
    for rep in linked_reports:
        updated_totals = dict(rep.totals_json or {})
        updated_totals["annotated_image_url"] = det_resp.annotated_image_url
        updated_totals["yolo_detections"] = [
            item.model_dump(mode="json") for item in det_resp.detections
        ]
        rep.totals_json = updated_totals

    db.commit()
    return det_resp


@router.post(
    "/analyze-pothole",
    response_model=PotholeImageAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Analyze pothole photo via RAG & Vision AI, compute material kgs, and generate report",
)
def analyze_pothole_image(
    file: UploadFile = File(...),
    road_name: str | None = Form(default=None),
    title: str | None = Form(default=None),
    project_id: uuid.UUID | None = Form(default=None),
    road_id: uuid.UUID | None = Form(default=None),
    latitude: float | None = Form(default=None),
    longitude: float | None = Form(default=None),
    gps_source: str | None = Form(default=None),
    gps_accuracy_m: float | None = Form(default=None),
    material_code: str | None = Form(default=None),
    vision_model: str | None = Form(default=None),
    currency: str = Form(default="USD"),
    notes: str | None = Form(default=None),
    surface_condition: SurfaceCondition = Form(default="unknown"),
    road_surface_type: RoadSurfaceType = Form(default="asphalt"),
    traffic_level: TrafficLevel = Form(default="medium"),
    repair_urgency: RepairUrgency = Form(default="permanent"),
    weather_condition: WeatherCondition = Form(default="unknown"),
    base_layer_damaged: bool = Form(default=False),
    reference_object_label: str | None = Form(default=None),
    reference_real_mm: float | None = Form(default=None, gt=0),
    reference_px: float | None = Form(default=None, gt=0),
    pothole_length_px: float | None = Form(default=None, gt=0),
    pothole_width_px: float | None = Form(default=None, gt=0),
    manual_length_m: float | None = Form(default=None, gt=0),
    manual_width_m: float | None = Form(default=None, gt=0),
    manual_depth_m: float | None = Form(default=None, gt=0),
    geometry_shape_mode: Literal[
        "auto", "bowl_paraboloid", "elliptical", "rectangular"
    ] = Form(default="auto"),
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
    vision_service: VisionAnalysisService = Depends(get_vision_service),
    rag_pipeline: RAGPipeline = Depends(get_rag_pipeline),
    estimation_engine: MaterialEstimationEngine = Depends(get_estimation_engine),
    yolo_service: YOLOPotholeService = Depends(get_yolo_service),
    actor: AuthenticatedActor = Depends(get_current_actor),
) -> PotholeImageAnalysisResponse:
    """Run photo -> RAG + Gemini Vision -> deterministic kg calculation -> Pothole & Report."""
    validate_coordinates(latitude, longitude, gps_accuracy_m)
    assert_project_access(db, actor, project_id)
    if project_id is not None and db.get(Project, project_id) is None:
        raise NotFoundError(f"Project '{project_id}' was not found.")
    if road_id is not None and db.get(Road, road_id) is None:
        raise NotFoundError(f"Road '{road_id}' was not found.")

    (
        clean_filename,
        media_type,
        canonical_mime,
        canonical_ext,
        payload_bytes,
    ) = _read_validated_upload(file, settings, images_only=True)

    rag_query = (
        "pothole repair material selection hot mix cold mix concrete tack coat compaction "
        f"depth thickness {road_name or ''} {notes or ''}"
    ).strip()
    rag_citations = retrieve_relevant_knowledge(db, rag_query, rag_pipeline, top_k=4)
    rag_context_used = len(rag_citations) > 0

    material_catalog_text = "\n".join(
        f"- {p.code}: {p.name} (density {p.compacted_density_kg_m3} kg/m3) — {p.specifications}"
        for p in MATERIAL_PRESETS.values()
    )
    rag_section = (
        "\n\nCompany Repair Guidelines (retrieved via RAG):\n"
        + "\n".join(
            f"[{idx + 1}] ({c.document_title} / {c.source_filename}): {c.content}"
            for idx, c in enumerate(rag_citations)
        )
        if rag_context_used
        else (
            "\n\nNo custom company repair manual uploaded; "
            "follow standard road engineering guidelines above."
        )
    )

    preferred_hint = (
        f"Inspector preferred material override: {material_code}."
        if material_code and material_code in MATERIAL_PRESETS
        else "Select the best repair material code from the catalog above."
    )
    prompt = (
        "You are an experienced civil pavement inspection assistant "
        "analyzing a road photograph.\n"
        "Carefully inspect ONLY the road pavement surface (ignore trees, sky, vehicles):\n"
        "1. Determine whether repairable pavement damage is visible (`pothole_detected` = true "
        "for potholes, large/deep cracks, alligator cracking, buckled/uplifted pavement slabs, "
        "road collapses, washouts, or edge breaks).\n"
        "2. Classify `damage_type` accurately (`pothole`, `alligator_cracking`, "
        "`longitudinal_crack`, `transverse_crack`, `pavement_heave`, `road_collapse`, "
        "`edge_break`, `surface_spalling`, or `no_pothole_detected`) and `severity` "
        "(`low`, `medium`, `high`, `critical`), plus `estimated_pothole_count` (total "
        "number of visible potholes or separate defects on the road).\n"
        "3. Provide normalized bounding coordinates `defect_x_min`, `defect_y_min`, "
        "`defect_x_max`, `defect_y_max` (values 0.0 to 1.0) tightly enclosing the primary "
        "foreground pavement defect area on the road.\n"
        "4. Provide a realistic visual estimate of `estimated_length_m`, "
        "`estimated_width_m`, and average repair depth `estimated_depth_m` in meters for "
        "the primary foreground defect using visual cues (lane line width ~0.10-0.15m, "
        "aggregate, curb, pavement slab).\n"
        "5. Choose `shape_mode` (`bowl_paraboloid` for natural cavities, `elliptical`, or "
        "`rectangular` for linear cracks/buckled slabs/milled cuts).\n"
        "6. Also report `surface_condition_observed` (`dry`, `damp`, `wet`, `standing_water`), "
        "`road_surface_observed` (`asphalt`, `concrete`, `composite`), and "
        "`base_layer_damage_visible` (true if sub-base gravel/soil or slab uplift is visible).\n"
        f"7. Choose `recommended_material_code` strictly from:\n{material_catalog_text}\n"
        f"{preferred_hint}\n"
        f"Context — Location: {road_name or 'Unspecified'}; "
        f"Notes: {notes or 'None'}.{rag_section}\n"
        "8. Write a concise, plain-English `condition_summary`, "
        "`material_rationale`, and 3-5 clear `recommended_repair_steps`."
    )

    vision_result, model_used = vision_service.analyze_pothole_image(
        payload_bytes,
        canonical_mime,
        prompt,
        requested_model=vision_model,
        system_instruction=(
            "Respond strictly with the JSON schema. Never invent impossible dimensions; "
            "be clear and practical for field maintenance crews."
        ),
    )

    inspection_id = uuid.uuid4()
    storage_key = f"inspections/{inspection_id}/{uuid.uuid4()}{canonical_ext}"
    stored_meta = storage.save_file(payload_bytes, storage_key, mime_type=canonical_mime)

    clean_road = road_name.strip()[:200] if road_name and road_name.strip() else None
    clean_title = (title or "").strip()[:200]
    if not clean_title:
        stem = Path(clean_filename).stem.strip() or "Road Photo"
        clean_title = (
            f"{clean_road} — {stem}" if clean_road else f"Road Inspection — {stem}"
        )[:200]
    if len(clean_title) < 3:
        clean_title = f"Road Inspection {clean_title}"

    normalized_currency = currency.strip().upper()[:3] or "USD"
    pothole_id: uuid.UUID | None = None
    measurement_id: uuid.UUID | None = None
    estimate_id: uuid.UUID | None = None
    report_id: uuid.UUID | None = None
    analyzed_measurement: AnalyzedMeasurementSummary | None = None
    material_items: list[AnalyzedMaterialItem] = []
    total_mass_kg = 0.0
    total_cost = 0.0
    measurement_confidence = 0.0
    recommended_method = ""
    recommendation_reasons: list[str] = []
    excluded_materials: list[dict[str, str]] = []
    bundle_assumptions: list[str] = []
    bundle_warnings: list[str] = []
    yolo_run: YOLOPipelineRunResult | None = None
    yolo_status = "weights_missing"
    yolo_error: str | None = None
    annotated_image_url: str | None = None
    yolo_detections: list[DetectedPotholeItem] = []
    pothole_breakdown: list[PotholeAnalysisBreakdownItem] = []
    total_potholes_analyzed = 0
    estimated_pothole_count = vision_result.estimated_pothole_count

    if yolo_service.is_weights_available():
        try:
            yolo_run = yolo_service.detect_and_segment(payload_bytes)
            yolo_status = "completed"
        except (CVWeightsMissingError, CVWeightsInvalidError, Exception) as exc:
            yolo_status = "failed"
            yolo_error = getattr(exc, "message", None) or str(exc)

    vision_fallback_bbox: dict[str, Any] | None = None
    vision_annotated_bytes: bytes | None = None
    if (
        vision_result.pothole_detected
        and (yolo_run is None or len(yolo_run.detections) == 0)
        and vision_result.defect_x_min is not None
        and vision_result.defect_y_min is not None
        and vision_result.defect_x_max is not None
        and vision_result.defect_y_max is not None
    ):
        try:
            prep_vis = preprocess_road_image(payload_bytes, apply_clahe=False)
            x1_px = vision_result.defect_x_min * prep_vis.width_px
            y1_px = vision_result.defect_y_min * prep_vis.height_px
            x2_px = vision_result.defect_x_max * prep_vis.width_px
            y2_px = vision_result.defect_y_max * prep_vis.height_px
            vis_label = f"AI: {vision_result.damage_type}"
            vision_annotated_bytes = render_annotated_image(
                prep_vis.original_rgb,
                [
                    DetectedVisualInstance(
                        index=1,
                        label=vis_label,
                        confidence=vision_result.confidence_score,
                        severity=vision_result.severity,
                        x_min=x1_px,
                        y_min=y1_px,
                        x_max=x2_px,
                        y_max=y2_px,
                        polygon_xy=None,
                    )
                ],
            )
            vision_fallback_bbox = {
                "x": round(vision_result.defect_x_min, 5),
                "y": round(vision_result.defect_y_min, 5),
                "width": round(vision_result.defect_x_max - vision_result.defect_x_min, 5),
                "height": round(vision_result.defect_y_max - vision_result.defect_y_min, 5),
                "x_min": round(vision_result.defect_x_min, 5),
                "y_min": round(vision_result.defect_y_min, 5),
                "x_max": round(vision_result.defect_x_max, 5),
                "y_max": round(vision_result.defect_y_max, 5),
                "x_min_px": round(x1_px, 2),
                "y_min_px": round(y1_px, 2),
                "x_max_px": round(x2_px, 2),
                "y_max_px": round(y2_px, 2),
            }
            if yolo_run is not None:
                yolo_status = "vision_localized"
                bundle_warnings.append(
                    "YOLO segmentation weights are trained on circular potholes and returned "
                    f"0 pavement matches; '{vision_result.damage_type}' was localized "
                    "via Vision AI."
                )
        except Exception as vis_exc:
            logger.debug("Optional Vision-AI bbox annotation skipped: %s", vis_exc)

    try:
        exif_meta = (
            yolo_run.exif_metadata
            if yolo_run is not None and yolo_run.exif_metadata
            else extract_gps_from_image_bytes(payload_bytes)
        )
        resolved_lat, resolved_lng, resolved_gps_src, resolved_gps_acc = resolve_inspection_gps(
            latitude=latitude,
            longitude=longitude,
            gps_source=gps_source,
            gps_accuracy_m=gps_accuracy_m,
            exif_metadata=exif_meta,
        )
        p_lat, p_lng, p_gps_src, p_gps_acc, p_gps_approx = derive_pothole_gps(
            pothole_lat=None,
            pothole_lng=None,
            pothole_source=None,
            pothole_accuracy_m=None,
            inspection_lat=resolved_lat,
            inspection_lng=resolved_lng,
            inspection_accuracy_m=resolved_gps_acc,
        )

        clean_notes = notes.strip()[:2000] if notes and notes.strip() else None
        inspection_row = Inspection(
            id=inspection_id,
            project_id=project_id,
            road_id=road_id,
            created_by_id=actor.user_id,
            title=clean_title,
            description=clean_notes or vision_result.condition_summary,
            road_name_snapshot=clean_road,
            status="completed",
            capture_source="manual_upload",
            latitude=resolved_lat,
            longitude=resolved_lng,
            gps_source=resolved_gps_src,
            gps_accuracy_m=resolved_gps_acc,
            geometry_geojson=(
                point_geojson(resolved_lat, resolved_lng)
                if resolved_lat is not None and resolved_lng is not None
                else None
            ),
            geom=(
                make_postgis_point_expr(db, resolved_lat, resolved_lng)
                if resolved_lat is not None and resolved_lng is not None
                else None
            ),
        )
        db.add(inspection_row)
        db.flush()

        # Derive calibration / measurement provenance honestly
        has_manual_dims = (
            manual_length_m is not None
            and manual_width_m is not None
            and manual_depth_m is not None
        )
        has_ref_scale = (
            reference_real_mm is not None
            and reference_px is not None
            and pothole_length_px is not None
            and pothole_width_px is not None
        )

        img_cal_status = (
            "calibrated" if (has_manual_dims or has_ref_scale) else "uncalibrated"
        )
        annotated_key: str | None = None
        if yolo_run is not None and (yolo_run.detections or vision_annotated_bytes is None):
            annotated_key = f"inspections/{inspection_id}/annotated/{uuid.uuid4()}.png"
            storage.save_file(yolo_run.annotated_image_bytes, annotated_key, mime_type="image/png")
        elif vision_annotated_bytes is not None:
            annotated_key = f"inspections/{inspection_id}/annotated/{uuid.uuid4()}.png"
            storage.save_file(vision_annotated_bytes, annotated_key, mime_type="image/png")

        image_row = InspectionImage(
            inspection_id=inspection_id,
            media_type=media_type,
            original_filename=clean_filename[:255] or f"upload{canonical_ext}",
            mime_type=canonical_mime,
            file_size_bytes=stored_meta.size_bytes,
            sha256_checksum=stored_meta.sha256_checksum,
            storage_backend=stored_meta.backend,
            storage_key=stored_meta.storage_key,
            width_px=yolo_run.image_width_px if yolo_run else None,
            height_px=yolo_run.image_height_px if yolo_run else None,
            latitude=resolved_lat,
            longitude=resolved_lng,
            gps_source=resolved_gps_src,
            gps_accuracy_m=resolved_gps_acc,
            geom=(
                make_postgis_point_expr(db, resolved_lat, resolved_lng)
                if resolved_lat is not None and resolved_lng is not None
                else None
            ),
            calibration_status=img_cal_status,
            annotated_storage_key=annotated_key,
            detection_status=yolo_status,
            detection_error=yolo_error,
            cv_model_name=yolo_run.model_name if yolo_run else None,
            inference_time_ms=yolo_run.inference_time_ms if yolo_run else None,
            detected_count=(
                len(yolo_run.detections)
                if yolo_run and yolo_run.detections
                else (1 if vision_fallback_bbox is not None else 0)
            ),
            last_detected_at=datetime.now(UTC) if (yolo_run or vision_fallback_bbox) else None,
            exif_metadata=exif_meta or None,
        )
        db.add(image_row)
        db.flush()

        image_url = f"/api/v1/inspections/images/{image_row.id}/content"
        if annotated_key is not None:
            annotated_image_url = f"/api/v1/inspections/images/{image_row.id}/annotated"

        if vision_result.pothole_detected:
            # Resolve provenance and dimensions
            pixel_gsd_mm: float | None = None
            if has_manual_dims:
                assert manual_length_m and manual_width_m and manual_depth_m
                resolved_len = manual_length_m
                resolved_wid = manual_width_m
                resolved_dep = manual_depth_m
                meas_source = "manual"
                verif_status: Literal["estimated", "physically_verified"] = "physically_verified"
                cal_status = "calibrated"
                cal_method = "field_tape_or_gauge"
                cal_ref = reference_object_label or "Field physical measurement"
                is_verified = True
                raw_conf = 0.95
            elif has_ref_scale:
                assert reference_real_mm and reference_px and pothole_length_px and pothole_width_px
                pixel_gsd_mm = reference_real_mm / reference_px
                resolved_len = max(0.05, (pothole_length_px * pixel_gsd_mm) / 1000.0)
                resolved_wid = max(0.05, (pothole_width_px * pixel_gsd_mm) / 1000.0)
                resolved_dep = manual_depth_m or vision_result.estimated_depth_m
                meas_source = "reference_scale"
                verif_status = (
                    "physically_verified" if manual_depth_m is not None else "estimated"
                )
                cal_status = "calibrated"
                cal_method = "reference_object_scale"
                cal_ref = (
                    f"{reference_object_label or 'Reference object'} "
                    f"({reference_real_mm:.0f} mm = {reference_px:.0f} px)"
                )
                is_verified = manual_depth_m is not None
                raw_conf = 0.88 if manual_depth_m is not None else 0.72
            else:
                resolved_len = vision_result.estimated_length_m
                resolved_wid = vision_result.estimated_width_m
                resolved_dep = vision_result.estimated_depth_m
                meas_source = "ai_uncalibrated_rgb"
                verif_status = "estimated"
                cal_status = "uncalibrated"
                cal_method = None
                cal_ref = "Uncalibrated single RGB image estimate"
                is_verified = False
                raw_conf = min(0.45, round(vision_result.confidence_score * 0.5, 2))

            resolved_shape: Literal["bowl_paraboloid", "elliptical", "rectangular"] = (
                geometry_shape_mode
                if geometry_shape_mode != "auto"
                else (
                    "rectangular"
                    if vision_result.shape_mode == "rectangular"
                    else "bowl_paraboloid"
                )
            )

            eff_surface_cond = (
                surface_condition
                if surface_condition != "unknown"
                else vision_result.surface_condition_observed
            )
            eff_road_type: RoadSurfaceType = (
                vision_result.road_surface_observed
                if road_surface_type == "asphalt"
                and vision_result.road_surface_observed in ("concrete", "composite")
                else road_surface_type
            )
            eff_base_damaged = base_layer_damaged or vision_result.base_layer_damage_visible

            db_specs = load_db_material_specs(db, currency=normalized_currency)
            preferred_code = (
                material_code.strip()
                if material_code and material_code.strip() and material_code != "auto"
                else None
            )

            def _to_material_item(line: Any) -> AnalyzedMaterialItem:
                return AnalyzedMaterialItem(
                    material_code=line.material_code,
                    material_name=line.material_name,
                    role=line.role,
                    calculation_basis=line.calculation_basis,
                    layer_thickness_m=line.layer_thickness_m,
                    treated_area_m2=line.treated_area_m2,
                    application_rate_kg_m2=line.application_rate_kg_m2,
                    mass_kg=line.mass_kg,
                    mass_tonnes=line.mass_tonnes,
                    volume_m3=line.volume_m3,
                    compacted_density_kg_m3=line.compacted_density_kg_m3,
                    compaction_allowance_pct=line.compaction_allowance_pct,
                    wastage_allowance_pct=line.wastage_allowance_pct,
                    applicable_allowance_factor=line.applicable_allowance_factor,
                    base_mass_kg=line.base_mass_kg,
                    price_per_kg=line.price_per_kg,
                    price_available=line.price_available,
                    is_indicative_price=line.is_indicative_price,
                    price_source=line.price_source,
                    estimated_cost=line.estimated_cost,
                    currency=line.currency,
                    formula=line.formula,
                    suitability_reason=line.suitability_reason,
                )

            yolo_instances = (
                list(yolo_run.detections) if yolo_run is not None and yolo_run.detections else []
            )
            defect_targets: list[Any] = yolo_instances if yolo_instances else [None]
            anchor_area_px = (
                max(1.0, yolo_instances[0].area_px) if yolo_instances else 1.0
            )
            aggregated_materials: dict[str, AnalyzedMaterialItem] = {}
            total_volume_sum = 0.0
            total_mass_kg = 0.0
            total_cost = 0.0
            primary_bundle: Any = None
            primary_measurement_row: Measurement | None = None

            for idx, det in enumerate(defect_targets):
                if idx == 0 or det is None:
                    d_len = resolved_len
                    d_wid = resolved_wid
                    d_dep = resolved_dep
                    d_src = meas_source
                    d_verif = verif_status
                    d_cal = cal_status
                    d_cal_method = cal_method
                    d_cal_ref = cal_ref
                    d_ref_label = reference_object_label
                    d_verified = is_verified
                    d_conf = raw_conf
                    d_gsd = pixel_gsd_mm
                else:
                    area_ratio = max(0.06, min(2.25, det.area_px / anchor_area_px))
                    lin_scale = math.sqrt(area_ratio)
                    d_len = max(0.10, round(resolved_len * lin_scale, 3))
                    d_wid = max(0.10, round(resolved_wid * lin_scale, 3))
                    d_dep = max(0.02, round(resolved_dep * math.sqrt(lin_scale), 3))
                    d_src = "ai_uncalibrated_rgb"
                    d_verif = "estimated"
                    d_cal = cal_status if has_ref_scale else "uncalibrated"
                    d_cal_method = "relative_yolo_mask_area"
                    d_cal_ref = "Scaled relative to primary pothole area (approximate)"
                    d_ref_label = None
                    d_verified = False
                    d_conf = min(0.42, round(det.confidence * 0.5, 2))
                    d_gsd = pixel_gsd_mm

                bundle_i = evaluate_measurement_and_materials(
                    length_m=d_len,
                    width_m=d_wid,
                    depth_m=d_dep,
                    shape_mode=resolved_shape,
                    measurement_source=d_src,
                    verification_status=d_verif,
                    calibration_status=d_cal,
                    calibration_method=d_cal_method,
                    calibration_reference=d_cal_ref,
                    reference_object_label=d_ref_label,
                    is_manually_verified=d_verified,
                    measurement_confidence=d_conf,
                    surface_condition=eff_surface_cond,
                    road_surface_type=eff_road_type,
                    traffic_level=traffic_level,
                    repair_urgency=repair_urgency,
                    base_layer_damaged=eff_base_damaged,
                    weather_condition=weather_condition,
                    preferred_material_code=preferred_code,
                    currency=normalized_currency,
                    db_specs=db_specs,
                    estimation_engine=estimation_engine,
                )
                plan_i = bundle_i.plan
                items_i = [_to_material_item(line) for line in plan_i.materials]

                for mat_item in items_i:
                    existing = aggregated_materials.get(mat_item.material_code)
                    if existing is None:
                        aggregated_materials[mat_item.material_code] = mat_item.model_copy()
                    else:
                        existing.mass_kg = round(existing.mass_kg + mat_item.mass_kg, 3)
                        existing.mass_tonnes = round(existing.mass_kg / 1000.0, 5)
                        existing.volume_m3 = round(existing.volume_m3 + mat_item.volume_m3, 6)
                        if (
                            existing.treated_area_m2 is not None
                            and mat_item.treated_area_m2 is not None
                        ):
                            existing.treated_area_m2 = round(
                                existing.treated_area_m2 + mat_item.treated_area_m2, 4
                            )
                        existing.base_mass_kg = round(
                            existing.base_mass_kg + mat_item.base_mass_kg, 3
                        )
                        existing.estimated_cost = round(
                            existing.estimated_cost + mat_item.estimated_cost, 2
                        )

                total_volume_sum += bundle_i.volume_m3
                total_mass_kg += plan_i.total_mass_kg
                total_cost += plan_i.total_estimated_cost

                p_label = (
                    det.label
                    if det is not None and idx > 0
                    else (vision_result.damage_type[:64] or "pothole")
                )
                p_severity = (
                    det.severity
                    if det is not None and idx > 0
                    else vision_result.severity
                )
                p_conf = (
                    det.confidence
                    if det is not None and idx > 0
                    else vision_result.confidence_score
                )
                p_notes = (
                    vision_result.condition_summary
                    if idx == 0
                    else (
                        f"Detected pothole #{det.index} ({round(det.confidence * 100)}% conf, "
                        f"{det.image_coverage_pct:.1f}% frame area). "
                        "Scaled relative to primary defect."
                        if det is not None
                        else vision_result.condition_summary
                    )
                )

                row_p = Pothole(
                    inspection_id=inspection_id,
                    image_id=image_row.id,
                    road_id=road_id,
                    label=p_label,
                    severity=p_severity,
                    confidence_score=p_conf,
                    detection_source=(
                        f"yolo:{yolo_run.model_name}"[:64]
                        if det is not None and yolo_run is not None
                        else (model_used or "gemini_multimodal")
                    ),
                    detection_index=(
                        det.index
                        if det is not None
                        else (1 if vision_fallback_bbox is not None else None)
                    ),
                    bbox_json=(
                        det.to_bbox_json()
                        if det is not None
                        else (vision_fallback_bbox if idx == 0 else None)
                    ),
                    segmentation_polygon_json=(
                        det.to_segmentation_json() if det is not None else None
                    ),
                    latitude=p_lat,
                    longitude=p_lng,
                    gps_source=p_gps_src,
                    gps_accuracy_m=p_gps_acc,
                    gps_is_approximate=p_gps_approx,
                    geometry_geojson=(
                        point_geojson(p_lat, p_lng)
                        if p_lat is not None and p_lng is not None
                        else None
                    ),
                    geom=(
                        make_postgis_point_expr(db, p_lat, p_lng)
                        if p_lat is not None and p_lng is not None
                        else None
                    ),
                    repair_status="open",
                    notes=p_notes,
                )
                db.add(row_p)
                db.flush()

                if det is not None or (idx == 0 and vision_fallback_bbox is not None):
                    yolo_detections.append(
                        _serialize_detected_pothole(row_p, fallback_index=idx + 1)
                    )

                meas_row_i = Measurement(
                    pothole_id=row_p.id,
                    length_m=bundle_i.length_m,
                    width_m=bundle_i.width_m,
                    depth_m=bundle_i.depth_m,
                    surface_area_m2=bundle_i.surface_area_m2,
                    volume_m3=bundle_i.volume_m3,
                    methodology=bundle_i.shape_mode,
                    measurement_source=bundle_i.measurement_source,
                    verification_status=bundle_i.verification_status,
                    calibration_status=bundle_i.calibration_status,
                    calibration_method=bundle_i.calibration_method,
                    calibration_reference=bundle_i.calibration_reference,
                    reference_object_label=bundle_i.reference_object_label,
                    is_manually_verified=bundle_i.is_manually_verified,
                    confidence_score=bundle_i.measurement_confidence,
                    pixel_gsd_mm=d_gsd,
                    assumptions_json=bundle_i.assumptions,
                )
                db.add(meas_row_i)
                db.flush()

                first_mat_i = items_i[0]
                mat_orm_i = db.scalar(
                    select(Material).where(Material.code == first_mat_i.material_code)
                )
                est_row_i = Estimate(
                    inspection_id=inspection_id,
                    pothole_id=row_p.id,
                    measurement_id=meas_row_i.id,
                    material_id=mat_orm_i.id if mat_orm_i is not None else None,
                    material_code=first_mat_i.material_code,
                    material_name=first_mat_i.material_name,
                    volume_m3=bundle_i.volume_m3,
                    compacted_density_kg_m3=first_mat_i.compacted_density_kg_m3,
                    compaction_allowance_pct=first_mat_i.compaction_allowance_pct,
                    wastage_allowance_pct=first_mat_i.wastage_allowance_pct,
                    applicable_allowance_factor=first_mat_i.applicable_allowance_factor,
                    mass_kg=first_mat_i.mass_kg,
                    price_per_kg=Decimal(str(first_mat_i.price_per_kg)),
                    estimated_cost=Decimal(str(first_mat_i.estimated_cost)),
                    currency=first_mat_i.currency,
                    verification_status=bundle_i.verification_status,
                    breakdown_json={
                        "recommended_method": plan_i.recommended_method,
                        "materials": [item.model_dump() for item in items_i],
                        "excluded_materials": plan_i.excluded_materials,
                        "recommendation_reasons": plan_i.reasons,
                        "total_mass_kg": plan_i.total_mass_kg,
                        "total_estimated_cost": plan_i.total_estimated_cost,
                        "warnings": bundle_i.warnings,
                        "deterministic_engine": True,
                    },
                    assumptions_json=bundle_i.assumptions,
                )
                db.add(est_row_i)
                db.flush()

                pothole_breakdown.append(
                    PotholeAnalysisBreakdownItem(
                        pothole_id=row_p.id,
                        index=idx + 1,
                        label=p_label,
                        severity=p_severity,
                        confidence_score=p_conf,
                        length_m=bundle_i.length_m,
                        width_m=bundle_i.width_m,
                        depth_m=bundle_i.depth_m,
                        surface_area_m2=bundle_i.surface_area_m2,
                        volume_m3=bundle_i.volume_m3,
                        total_mass_kg=round(plan_i.total_mass_kg, 2),
                        estimated_cost=round(plan_i.total_estimated_cost, 2),
                        currency=normalized_currency,
                        primary_material_name=first_mat_i.material_name,
                    )
                )

                if idx == 0:
                    pothole_id = row_p.id
                    measurement_id = meas_row_i.id
                    estimate_id = est_row_i.id
                    primary_bundle = bundle_i
                    primary_measurement_row = meas_row_i

            assert primary_bundle is not None and primary_measurement_row is not None
            material_items = list(aggregated_materials.values())
            total_mass_kg = round(total_mass_kg, 2)
            total_cost = round(total_cost, 2)
            total_potholes_analyzed = len(pothole_breakdown)
            estimated_pothole_count = max(
                total_potholes_analyzed, vision_result.estimated_pothole_count
            )

            plan = primary_bundle.plan
            recommended_method = plan.recommended_method
            recommendation_reasons = plan.reasons
            excluded_materials = plan.excluded_materials
            bundle_assumptions = primary_bundle.assumptions
            bundle_warnings = [*primary_bundle.warnings, *bundle_warnings]
            if vision_result.estimated_pothole_count > total_potholes_analyzed:
                bundle_warnings.append(
                    f"Vision AI counted ~{vision_result.estimated_pothole_count} defects along "
                    f"this road stretch while {total_potholes_analyzed} foreground/midground "
                    "defects were individually localized and summed; verify remaining distant "
                    "potholes on-site."
                )
            measurement_confidence = primary_bundle.measurement_confidence

            analyzed_measurement = AnalyzedMeasurementSummary(
                length_m=primary_measurement_row.length_m,
                width_m=primary_measurement_row.width_m,
                depth_m=primary_measurement_row.depth_m,
                surface_area_m2=primary_bundle.surface_area_m2,
                volume_m3=round(total_volume_sum, 6),
                shape_mode=primary_bundle.shape_mode,
                measurement_source=primary_bundle.measurement_source,
                verification_status=primary_bundle.verification_status,
                calibration_status=primary_bundle.calibration_status,
                calibration_method=primary_bundle.calibration_method,
                calibration_reference=primary_bundle.calibration_reference,
                is_manually_verified=primary_bundle.is_manually_verified,
                measurement_confidence=primary_bundle.measurement_confidence,
                volume_formula=primary_bundle.volume_formula,
            )

            report_title = f"Pothole Repair Report — {clean_road or clean_title}"[:200]
            steps_md = "\n".join(
                f"{idx + 1}. {step}"
                for idx, step in enumerate(vision_result.recommended_repair_steps)
            )
            reasons_md = "\n".join(f"- {r}" for r in recommendation_reasons)
            ai_narrative = (
                f"Recommended Method: {recommended_method}\n\n"
                f"{reasons_md}\n\n"
                + (f"Recommended Repair Steps:\n{steps_md}" if steps_md else "")
            ).strip()

            report_row = Report(
                inspection_id=inspection_id,
                project_id=project_id,
                title=report_title,
                report_type="pothole_repair_report",
                status="final",
                summary_markdown=vision_result.condition_summary,
                ai_narrative=ai_narrative,
                generated_at=datetime.now(UTC),
                totals_json={
                    "image_id": str(image_row.id),
                    "image_url": image_url,
                    "annotated_image_url": annotated_image_url,
                    "yolo_detections": [
                        item.model_dump(mode="json") for item in yolo_detections
                    ],
                    "pothole_breakdown": [
                        item.model_dump(mode="json") for item in pothole_breakdown
                    ],
                    "pothole_id": str(pothole_id),
                    "road_name": clean_road or clean_title,
                    "damage_type": vision_result.damage_type,
                    "severity": vision_result.severity,
                    "confidence_score": vision_result.confidence_score,
                    "measurement_confidence": measurement_confidence,
                    "recommended_method": recommended_method,
                    "recommendation_reasons": recommendation_reasons,
                    "excluded_materials": excluded_materials,
                    "assumptions": bundle_assumptions,
                    "warnings": bundle_warnings,
                    "measurements": analyzed_measurement.model_dump(),
                    "materials": [item.model_dump() for item in material_items],
                    "repair_steps": vision_result.recommended_repair_steps,
                    "rag_context_used": rag_context_used,
                    "rag_citations": [c.model_dump() for c in rag_citations],
                    "total_potholes": total_potholes_analyzed,
                    "estimated_pothole_count": estimated_pothole_count,
                    "total_volume_m3": round(total_volume_sum, 6),
                    "total_mass_kg": total_mass_kg,
                    "total_cost_usd": total_cost,
                    "currency": normalized_currency,
                    "gps_latitude": resolved_lat,
                    "gps_longitude": resolved_lng,
                    "gps_source": resolved_gps_src,
                    "gps_accuracy_m": resolved_gps_acc,
                    "gps_is_approximate": p_gps_approx if pothole_id is not None else False,
                },
            )
            db.add(report_row)
            db.flush()
            report_id = report_row.id

        db.commit()
    except Exception:
        db.rollback()
        try:
            storage.delete_file(stored_meta.storage_key)
        except Exception as cleanup_exc:
            logger.warning(
                "Failed to roll back stored object '%s' after DB error: %s",
                stored_meta.storage_key,
                cleanup_exc,
            )
        raise

    return PotholeImageAnalysisResponse(
        inspection_id=inspection_id,
        image_id=image_row.id,
        image_url=image_url,
        pothole_id=pothole_id,
        measurement_id=measurement_id,
        estimate_id=estimate_id,
        report_id=report_id,
        pothole_detected=vision_result.pothole_detected,
        damage_type=vision_result.damage_type,
        severity=vision_result.severity,
        confidence_score=vision_result.confidence_score,
        measurement_confidence=measurement_confidence,
        recommended_method=recommended_method,
        condition_summary=vision_result.condition_summary,
        material_rationale=" ".join(recommendation_reasons) or vision_result.material_rationale,
        recommendation_reasons=recommendation_reasons,
        excluded_materials=excluded_materials,
        assumptions=bundle_assumptions,
        warnings=bundle_warnings,
        recommended_repair_steps=vision_result.recommended_repair_steps,
        measurements=analyzed_measurement,
        materials=material_items,
        total_mass_kg=total_mass_kg,
        total_estimated_cost=total_cost,
        currency=normalized_currency,
        rag_context_used=rag_context_used,
        rag_citations=rag_citations,
        model_used=model_used,
        annotated_image_url=annotated_image_url,
        yolo_status=yolo_status,
        yolo_detected_count=len(yolo_detections) if yolo_run is not None else None,
        yolo_detections=yolo_detections,
        total_potholes=total_potholes_analyzed,
        estimated_pothole_count=estimated_pothole_count,
        pothole_breakdown=pothole_breakdown,
        gps_latitude=resolved_lat,
        gps_longitude=resolved_lng,
        gps_source=resolved_gps_src,
        gps_accuracy_m=resolved_gps_acc,
        gps_is_approximate=p_gps_approx if pothole_id is not None else False,
    )


@router.get(
    "/{inspection_id}",
    response_model=InspectionDetailResponse,
    summary="Get inspection details by ID",
)
def get_inspection(
    inspection_id: uuid.UUID,
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
) -> InspectionDetailResponse:
    """Return full inspection details including nested media metadata and potholes."""
    inspection = db.scalar(
        select(Inspection)
        .options(selectinload(Inspection.images), selectinload(Inspection.potholes))
        .where(Inspection.id == inspection_id)
    )
    if inspection is None:
        raise NotFoundError(
            f"Inspection '{inspection_id}' was not found.",
            details={"inspection_id": str(inspection_id)},
        )

    estimate_count = (
        db.scalar(select(func.count(Estimate.id)).where(Estimate.inspection_id == inspection.id))
        or 0
    )
    return _build_inspection_detail(
        inspection,
        storage=storage,
        estimate_count=int(estimate_count),
    )
