"""Inspection CRUD and multipart media upload endpoints."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import (
    get_app_settings,
    get_db_session,
    get_estimation_engine,
    get_rag_pipeline,
    get_storage,
    get_vision_service,
)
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
    InspectionCreateRequest,
    InspectionDetailResponse,
    InspectionImageRead,
    InspectionListResponse,
    InspectionStatus,
    InspectionSummary,
    InspectionUploadResponse,
    MediaType,
    PotholeImageAnalysisResponse,
    PotholeSummary,
)
from app.services.ai import VisionAnalysisService
from app.services.estimation import EstimationRequest, MaterialEstimationEngine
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
    material_code: str | None = Form(default=None),
    vision_model: str | None = Form(default=None),
    currency: str = Form(default="USD"),
    notes: str | None = Form(default=None),
    db: Session = Depends(get_db_session),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_app_settings),
    vision_service: VisionAnalysisService = Depends(get_vision_service),
    rag_pipeline: RAGPipeline = Depends(get_rag_pipeline),
    estimation_engine: MaterialEstimationEngine = Depends(get_estimation_engine),
) -> PotholeImageAnalysisResponse:
    """Run photo -> RAG + Gemini Vision -> deterministic kg calculation -> Pothole & Report."""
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
        "Carefully inspect the photograph:\n"
        "1. Determine whether an actual road pothole or pavement cavity "
        "is visible (`pothole_detected`).\n"
        "2. Classify `damage_type` (pothole, alligator_cracking, edge_break, "
        "surface_spalling, or no_pothole_detected) and `severity` "
        "(low, medium, high, critical).\n"
        "3. Provide a realistic visual estimate of `estimated_length_m`, "
        "`estimated_width_m`, and average `estimated_depth_m` in meters using "
        "visual cues (aggregate, curb height, lane markings, tire scale).\n"
        "4. Choose `shape_mode` (`elliptical` for rounded potholes, "
        "`rectangular` for milled/square breaks).\n"
        f"5. Choose `recommended_material_code` strictly from:\n{material_catalog_text}\n"
        f"{preferred_hint}\n"
        f"Context — Location: {road_name or 'Unspecified'}; "
        f"Notes: {notes or 'None'}.{rag_section}\n"
        "6. Write a concise, plain-English `condition_summary`, "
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

    try:
        clean_notes = notes.strip()[:2000] if notes and notes.strip() else None
        inspection_row = Inspection(
            id=inspection_id,
            title=clean_title,
            description=clean_notes or vision_result.condition_summary,
            road_name_snapshot=clean_road,
            status="completed",
            capture_source="manual_upload",
        )
        db.add(inspection_row)
        db.flush()

        image_row = InspectionImage(
            inspection_id=inspection_id,
            media_type=media_type,
            original_filename=clean_filename[:255] or f"upload{canonical_ext}",
            mime_type=canonical_mime,
            file_size_bytes=stored_meta.size_bytes,
            sha256_checksum=stored_meta.sha256_checksum,
            storage_backend=stored_meta.backend,
            storage_key=stored_meta.storage_key,
            calibration_status="uncalibrated",
        )
        db.add(image_row)
        db.flush()

        image_url = f"/api/v1/inspections/images/{image_row.id}/content"

        if vision_result.pothole_detected:
            chosen_code = (
                material_code.strip()
                if material_code and material_code.strip() in MATERIAL_PRESETS
                else (
                    vision_result.recommended_material_code
                    if vision_result.recommended_material_code in MATERIAL_PRESETS
                    else "hot_mix_asphalt"
                )
            )
            primary_preset = MATERIAL_PRESETS[chosen_code]

            primary_calc = estimation_engine.calculate(
                EstimationRequest(
                    length=vision_result.estimated_length_m,
                    width=vision_result.estimated_width_m,
                    depth=vision_result.estimated_depth_m,
                    dimension_unit="m",
                    shape_mode=vision_result.shape_mode,
                    material_code=primary_preset.code,
                    compacted_density=primary_preset.compacted_density_kg_m3,
                    density_unit="kg/m3",
                    material_price=primary_preset.default_price_per_kg,
                    price_unit="per_kg",
                    currency=normalized_currency,
                    compaction_allowance_pct=primary_preset.default_compaction_allowance_pct,
                    wastage_allowance_pct=primary_preset.default_wastage_allowance_pct,
                    measurement_verification_status="estimated",
                    calibration_reference="AI visual estimate from uploaded photo",
                )
            )

            material_items.append(
                AnalyzedMaterialItem(
                    material_code=primary_calc.material_code,
                    material_name=primary_calc.material_name,
                    role="primary_fill",
                    mass_kg=primary_calc.mass_kg,
                    mass_tonnes=primary_calc.mass_tonnes,
                    volume_m3=primary_calc.volume_m3,
                    compacted_density_kg_m3=primary_calc.compacted_density_kg_m3,
                    compaction_allowance_pct=primary_calc.compaction_allowance_pct,
                    wastage_allowance_pct=primary_calc.wastage_allowance_pct,
                    applicable_allowance_factor=primary_calc.applicable_allowance_factor,
                    price_per_kg=primary_calc.price_per_kg,
                    estimated_cost=primary_calc.estimated_cost,
                    currency=primary_calc.currency,
                )
            )

            # Calculate bonding tack coat for asphalt/bitumen patches
            if chosen_code in ("hot_mix_asphalt", "cold_mix_asphalt", "polymer_modified_bitumen"):
                tack_preset = MATERIAL_PRESETS["bitumen_tack_coat"]
                tack_calc = estimation_engine.calculate(
                    EstimationRequest(
                        length=vision_result.estimated_length_m,
                        width=vision_result.estimated_width_m,
                        depth=0.00035,  # ~0.35 L/m² standard tack coat film thickness
                        dimension_unit="m",
                        shape_mode=vision_result.shape_mode,
                        material_code=tack_preset.code,
                        compacted_density=tack_preset.compacted_density_kg_m3,
                        density_unit="kg/m3",
                        material_price=tack_preset.default_price_per_kg,
                        price_unit="per_kg",
                        currency=normalized_currency,
                        compaction_allowance_pct=tack_preset.default_compaction_allowance_pct,
                        wastage_allowance_pct=tack_preset.default_wastage_allowance_pct,
                        measurement_verification_status="estimated",
                        calibration_reference="Surface area tack coat bonding allowance",
                    )
                )
                material_items.append(
                    AnalyzedMaterialItem(
                        material_code=tack_calc.material_code,
                        material_name=tack_calc.material_name,
                        role="bonding_coat",
                        mass_kg=tack_calc.mass_kg,
                        mass_tonnes=tack_calc.mass_tonnes,
                        volume_m3=tack_calc.volume_m3,
                        compacted_density_kg_m3=tack_calc.compacted_density_kg_m3,
                        compaction_allowance_pct=tack_calc.compaction_allowance_pct,
                        wastage_allowance_pct=tack_calc.wastage_allowance_pct,
                        applicable_allowance_factor=tack_calc.applicable_allowance_factor,
                        price_per_kg=tack_calc.price_per_kg,
                        estimated_cost=tack_calc.estimated_cost,
                        currency=tack_calc.currency,
                    )
                )

            total_mass_kg = round(sum(m.mass_kg for m in material_items), 3)
            total_cost = round(sum(m.estimated_cost for m in material_items), 2)

            pothole_row = Pothole(
                inspection_id=inspection_id,
                image_id=image_row.id,
                label=vision_result.damage_type[:64] or "pothole",
                severity=vision_result.severity,
                confidence_score=vision_result.confidence_score,
                detection_source="gemini_multimodal",
                repair_status="open",
                notes=vision_result.condition_summary,
            )
            db.add(pothole_row)
            db.flush()
            pothole_id = pothole_row.id

            half_len = vision_result.estimated_length_m / 2.0
            half_wid = vision_result.estimated_width_m / 2.0
            surface_area_m2 = round(
                (
                    math.pi * half_len * half_wid
                    if vision_result.shape_mode == "elliptical"
                    else vision_result.estimated_length_m * vision_result.estimated_width_m
                ),
                6,
            )
            measurement_row = Measurement(
                pothole_id=pothole_row.id,
                length_m=primary_calc.normalized_dimensions_m.length_m,
                width_m=primary_calc.normalized_dimensions_m.width_m,
                depth_m=primary_calc.normalized_dimensions_m.depth_m,
                surface_area_m2=surface_area_m2,
                volume_m3=primary_calc.volume_m3,
                methodology=vision_result.shape_mode,
                verification_status="estimated",
                calibration_status="uncalibrated",
                calibration_reference="AI visual estimate from uploaded photo",
                confidence_score=vision_result.confidence_score,
            )
            db.add(measurement_row)
            db.flush()
            measurement_id = measurement_row.id

            analyzed_measurement = AnalyzedMeasurementSummary(
                length_m=measurement_row.length_m,
                width_m=measurement_row.width_m,
                depth_m=measurement_row.depth_m,
                surface_area_m2=surface_area_m2,
                volume_m3=measurement_row.volume_m3,
                shape_mode=vision_result.shape_mode,
                verification_status="estimated",
                calibration_status="uncalibrated",
            )

            material_orm = db.scalar(
                select(Material).where(Material.code == primary_calc.material_code)
            )
            estimate_row = Estimate(
                inspection_id=inspection_id,
                pothole_id=pothole_row.id,
                measurement_id=measurement_row.id,
                material_id=material_orm.id if material_orm is not None else None,
                material_code=primary_calc.material_code,
                material_name=primary_calc.material_name,
                volume_m3=primary_calc.volume_m3,
                compacted_density_kg_m3=primary_calc.compacted_density_kg_m3,
                compaction_allowance_pct=primary_calc.compaction_allowance_pct,
                wastage_allowance_pct=primary_calc.wastage_allowance_pct,
                applicable_allowance_factor=primary_calc.applicable_allowance_factor,
                mass_kg=primary_calc.mass_kg,
                price_per_kg=Decimal(str(primary_calc.price_per_kg)),
                estimated_cost=Decimal(str(primary_calc.estimated_cost)),
                currency=primary_calc.currency,
                verification_status="estimated",
                breakdown_json={
                    **primary_calc.breakdown,
                    "materials": [item.model_dump() for item in material_items],
                    "total_mass_kg": total_mass_kg,
                    "total_estimated_cost": total_cost,
                },
                assumptions_json=primary_calc.assumptions,
            )
            db.add(estimate_row)
            db.flush()
            estimate_id = estimate_row.id

            report_title = f"Pothole Repair Report — {clean_road or clean_title}"[:200]
            steps_md = "\n".join(
                f"{idx + 1}. {step}"
                for idx, step in enumerate(vision_result.recommended_repair_steps)
            )
            ai_narrative = (
                f"{vision_result.material_rationale}\n\n"
                + (f"Recommended Repair Steps:\n{steps_md}" if steps_md else "")
            ).strip()

            report_row = Report(
                inspection_id=inspection_id,
                title=report_title,
                report_type="pothole_repair_report",
                status="final",
                summary_markdown=vision_result.condition_summary,
                ai_narrative=ai_narrative,
                generated_at=datetime.now(UTC),
                totals_json={
                    "image_id": str(image_row.id),
                    "image_url": image_url,
                    "pothole_id": str(pothole_row.id),
                    "road_name": clean_road or clean_title,
                    "damage_type": vision_result.damage_type,
                    "severity": vision_result.severity,
                    "confidence_score": vision_result.confidence_score,
                    "measurements": analyzed_measurement.model_dump(),
                    "materials": [item.model_dump() for item in material_items],
                    "repair_steps": vision_result.recommended_repair_steps,
                    "rag_context_used": rag_context_used,
                    "rag_citations": [c.model_dump() for c in rag_citations],
                    "total_potholes": 1,
                    "total_volume_m3": measurement_row.volume_m3,
                    "total_mass_kg": total_mass_kg,
                    "total_cost_usd": total_cost,
                    "currency": normalized_currency,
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
        condition_summary=vision_result.condition_summary,
        material_rationale=vision_result.material_rationale,
        recommended_repair_steps=vision_result.recommended_repair_steps,
        measurements=analyzed_measurement,
        materials=material_items,
        total_mass_kg=total_mass_kg,
        total_estimated_cost=total_cost,
        currency=normalized_currency,
        rag_context_used=rag_context_used,
        rag_citations=rag_citations,
        model_used=model_used,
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
