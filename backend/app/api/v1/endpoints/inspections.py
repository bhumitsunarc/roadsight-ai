"""Inspection CRUD and multipart media upload endpoints."""

from __future__ import annotations

import math
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_app_settings, get_db_session, get_storage
from app.core.config import Settings
from app.core.constants import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_MEDIA_EXTENSIONS,
    ALLOWED_MEDIA_MIME_TYPES,
    EXTENSION_TO_CANONICAL_MIME,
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
from app.models.pothole import Pothole
from app.models.project import Project
from app.models.road import Road
from app.schemas.inspection import (
    CaptureSource,
    InspectionCreateRequest,
    InspectionDetailResponse,
    InspectionImageRead,
    InspectionListResponse,
    InspectionStatus,
    InspectionSummary,
    InspectionUploadResponse,
    MediaType,
    PotholeSummary,
)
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
            download_url_hint=storage.get_url(img.storage_key),
            width_px=img.width_px,
            height_px=img.height_px,
            duration_seconds=img.duration_seconds,
            latitude=img.latitude,
            longitude=img.longitude,
            captured_at=img.captured_at,
            calibration_status=img.calibration_status,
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
) -> InspectionDetailResponse:
    """Create a road inspection record after verifying optional project/road foreign keys."""
    if payload.project_id is not None and db.get(Project, payload.project_id) is None:
        raise NotFoundError(
            f"Project '{payload.project_id}' was not found.",
            details={"project_id": str(payload.project_id)},
        )
    if payload.road_id is not None and db.get(Road, payload.road_id) is None:
        raise NotFoundError(
            f"Road '{payload.road_id}' was not found.",
            details={"road_id": str(payload.road_id)},
        )

    inspection = Inspection(
        project_id=payload.project_id,
        road_id=payload.road_id,
        title=payload.title,
        description=payload.description,
        road_name_snapshot=payload.road_name_snapshot,
        inspector_name=payload.inspector_name,
        status="pending",
        capture_source=payload.capture_source,
        latitude=payload.latitude,
        longitude=payload.longitude,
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
    title: str | None = Form(default=None),
    road_name_snapshot: str | None = Form(default=None),
    latitude: float | None = Form(default=None, ge=-90.0, le=90.0),
    longitude: float | None = Form(default=None, ge=-180.0, le=180.0),
    capture_source: CaptureSource = Form(default="manual_upload"),
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
) -> InspectionUploadResponse:
    """Validate, stream-read, store media to StorageBackend, and persist InspectionImage."""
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
                title=cleaned_title[:200],
                road_name_snapshot=road_name_snapshot.strip()[:200]
                if road_name_snapshot and road_name_snapshot.strip()
                else None,
                status="uploaded",
                capture_source=capture_source,
                latitude=latitude,
                longitude=longitude,
            )
            db.add(inspection_row)
            db.flush()
        elif existing_inspection.status == "pending":
            existing_inspection.status = "uploaded"

        image_row = InspectionImage(
            inspection_id=target_inspection_id,
            media_type=media_type,
            original_filename=clean_filename[:255] or f"upload{canonical_ext}",
            mime_type=canonical_mime,
            file_size_bytes=stored_meta.size_bytes,
            sha256_checksum=stored_meta.sha256_checksum,
            storage_backend=stored_meta.backend,
            storage_key=stored_meta.storage_key,
            latitude=latitude,
            longitude=longitude,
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
