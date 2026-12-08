"""Unit tests for LocalDiskStorageBackend, S3StorageBackend, and key validation."""

from __future__ import annotations

import hashlib
import io

import pytest

from app.core.exceptions import StorageNotConfiguredError
from app.storage.local import LocalDiskStorageBackend
from app.storage.s3 import S3StorageBackend


def test_local_storage_bytes_and_stream_roundtrip_with_sha256(
    storage_backend: LocalDiskStorageBackend,
) -> None:
    payload = b"\x89PNG\r\n\x1a\nroad-pothole-frame-payload"
    expected_sha = hashlib.sha256(payload).hexdigest()

    meta = storage_backend.save_file(
        payload,
        "inspections/001/frame.png",
        mime_type="image/png",
    )
    assert meta.backend == "local"
    assert meta.storage_key == "inspections/001/frame.png"
    assert meta.size_bytes == len(payload)
    assert meta.mime_type == "image/png"
    assert meta.sha256_checksum == expected_sha

    assert storage_backend.exists("inspections/001/frame.png") is True
    assert storage_backend.get_file("inspections/001/frame.png") == payload
    assert storage_backend.get_url("inspections/001/frame.png") == (
        "/local-storage/inspections/001/frame.png"
    )

    # Stream save via BinaryIO (multi-chunk capable)
    stream_payload = b"video-stream-" * 2048
    stream_meta = storage_backend.save_file(
        io.BytesIO(stream_payload),
        "inspections/001/clip.mp4",
        mime_type="video/mp4",
    )
    assert stream_meta.size_bytes == len(stream_payload)
    assert stream_meta.sha256_checksum == hashlib.sha256(stream_payload).hexdigest()
    assert storage_backend.get_file("inspections/001/clip.mp4") == stream_payload

    assert storage_backend.delete_file("inspections/001/frame.png") is True
    assert storage_backend.exists("inspections/001/frame.png") is False
    assert storage_backend.delete_file("inspections/001/frame.png") is False

    with pytest.raises(FileNotFoundError):
        storage_backend.get_file("inspections/001/frame.png")


@pytest.mark.parametrize(
    "bad_key",
    [
        "",
        "   ",
        "../escape.png",
        "inspections/../../escape.png",
        "./relative.png",
        "/etc/passwd",
        "C:\\Windows\\system32\\bad.png",
        "D:/abs/path.png",
        "inspections\\backslash.png",
        "inspections/null\x00byte.png",
    ],
)
def test_local_storage_rejects_path_traversal_and_unsafe_keys(
    storage_backend: LocalDiskStorageBackend,
    bad_key: str,
) -> None:
    with pytest.raises(ValueError):
        storage_backend.save_file(b"data", bad_key, mime_type="image/png")

    with pytest.raises(ValueError):
        storage_backend.exists(bad_key)

    with pytest.raises(ValueError):
        storage_backend.get_file(bad_key)

    with pytest.raises(ValueError):
        storage_backend.delete_file(bad_key)


def test_s3_storage_unconfigured_raises_explicit_error() -> None:
    backend = S3StorageBackend(bucket="", access_key_id="", secret_access_key="")
    assert backend.is_configured is False

    with pytest.raises(StorageNotConfiguredError):
        backend.save_file(b"hello", "inspections/1/test.png", mime_type="image/png")

    with pytest.raises(StorageNotConfiguredError):
        backend.get_file("inspections/1/test.png")

    with pytest.raises(StorageNotConfiguredError):
        backend.exists("inspections/1/test.png")

    with pytest.raises(StorageNotConfiguredError):
        backend.delete_file("inspections/1/test.png")


def test_s3_storage_url_formatting() -> None:
    aws_s3 = S3StorageBackend(
        bucket="roadsight-media",
        region="us-west-2",
        access_key_id="ak",
        secret_access_key="sk",
    )
    assert aws_s3.get_url("inspections/1/a.jpg") == (
        "https://roadsight-media.s3.us-west-2.amazonaws.com/inspections/1/a.jpg"
    )

    minio_s3 = S3StorageBackend(
        bucket="roadsight-media",
        endpoint_url="http://localhost:9000/",
        access_key_id="ak",
        secret_access_key="sk",
    )
    assert minio_s3.get_url("inspections/1/a.jpg") == (
        "http://localhost:9000/roadsight-media/inspections/1/a.jpg"
    )
