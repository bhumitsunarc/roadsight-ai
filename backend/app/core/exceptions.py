"""Unified error codes, domain exceptions, and FastAPI exception handlers."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger, get_request_id

logger = get_logger("app.core.exceptions")


class ErrorCode(StrEnum):
    """Canonical error codes returned in the unified error envelope."""

    VALIDATION_ERROR = "VALIDATION_ERROR"
    BAD_REQUEST = "BAD_REQUEST"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    AI_NOT_CONFIGURED = "AI_NOT_CONFIGURED"
    AI_RATE_LIMITED = "AI_RATE_LIMITED"
    AI_SERVICE_ERROR = "AI_SERVICE_ERROR"
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"


HTTP_STATUS_TO_ERROR_CODE: dict[int, ErrorCode] = {
    400: ErrorCode.BAD_REQUEST,
    401: ErrorCode.UNAUTHORIZED,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.NOT_FOUND,
    413: ErrorCode.PAYLOAD_TOO_LARGE,
    415: ErrorCode.UNSUPPORTED_MEDIA_TYPE,
    422: ErrorCode.VALIDATION_ERROR,
    429: ErrorCode.AI_RATE_LIMITED,
    502: ErrorCode.AI_SERVICE_ERROR,
    503: ErrorCode.DATABASE_UNAVAILABLE,
}


class AppException(Exception):
    """Base application exception rendered into the unified error envelope."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.INTERNAL_SERVER_ERROR,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: dict[str, Any] | list[Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details: dict[str, Any] | list[Any] = details if details is not None else {}


class BadRequestError(AppException):
    def __init__(
        self,
        message: str = "Bad request.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.BAD_REQUEST,
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class UnauthorizedError(AppException):
    def __init__(
        self,
        message: str = "Authentication is required.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.UNAUTHORIZED,
            status_code=status.HTTP_401_UNAUTHORIZED,
            details=details,
        )


class ForbiddenError(AppException):
    def __init__(
        self,
        message: str = "You do not have permission to access this resource.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.FORBIDDEN,
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )


class ValidationAppError(AppException):
    def __init__(
        self,
        message: str = "Request validation failed.",
        *,
        details: dict[str, Any] | list[Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.VALIDATION_ERROR,
            status_code=422,
            details=details,
        )


class NotFoundError(AppException):
    def __init__(
        self,
        message: str = "Requested resource was not found.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
            details=details,
        )


class PayloadTooLargeError(AppException):
    def __init__(
        self,
        message: str = "Uploaded payload exceeds maximum allowed size.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.PAYLOAD_TOO_LARGE,
            status_code=413,
            details=details,
        )


class UnsupportedMediaTypeError(AppException):
    def __init__(
        self,
        message: str = "Unsupported media type.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.UNSUPPORTED_MEDIA_TYPE,
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            details=details,
        )


class DatabaseUnavailableError(AppException):
    def __init__(
        self,
        message: str = "Database is not configured or is currently unreachable.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.DATABASE_UNAVAILABLE,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class AINotConfiguredError(AppException):
    def __init__(
        self,
        message: str = "GEMINI_API_KEY is not configured on the backend.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.AI_NOT_CONFIGURED,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class AIRateLimitError(AppException):
    def __init__(
        self,
        message: str = "AI service rate limit exceeded. Please retry shortly.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.AI_RATE_LIMITED,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details=details,
        )


class AIServiceError(AppException):
    def __init__(
        self,
        message: str = "Upstream AI service failed to process the request.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            code=ErrorCode.AI_SERVICE_ERROR,
            status_code=status.HTTP_502_BAD_GATEWAY,
            details=details,
        )


class StorageError(AppException):
    def __init__(
        self,
        message: str = "Storage backend operation failed.",
        *,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: ErrorCode = ErrorCode.INTERNAL_SERVER_ERROR,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code=code, status_code=status_code, details=details)


class StorageNotConfiguredError(StorageError):
    def __init__(
        self,
        message: str = "S3 storage backend is selected but credentials/bucket are not configured.",
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code=ErrorCode.INTERNAL_SERVER_ERROR,
            details=details,
        )


def _resolve_request_id(request: Request | None, explicit_request_id: str | None = None) -> str:
    if explicit_request_id and explicit_request_id != "-":
        return explicit_request_id
    ctx_id = get_request_id()
    if ctx_id and ctx_id != "-":
        return ctx_id
    if request is not None:
        header_id = request.headers.get("X-Request-ID")
        if header_id:
            return header_id
        state_id = getattr(request.state, "request_id", None)
        if isinstance(state_id, str) and state_id:
            return state_id
    return "unknown"


def _sanitize_json_value(value: Any) -> Any:
    """Recursively convert non-finite floats so payloads stay strictly JSON-compliant."""
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return str(value)
        return value
    if isinstance(value, dict):
        return {_sanitize_json_value(k): _sanitize_json_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_json_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_sanitize_json_value(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return [_sanitize_json_value(item) for item in value]
    return value


def build_error_envelope(
    code: ErrorCode | str,
    message: str,
    *,
    details: Any = None,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Construct the standardized JSON error envelope."""
    resolved_code = code.value if isinstance(code, ErrorCode) else str(code)
    resolved_id = request_id if request_id and request_id != "-" else get_request_id()
    if not resolved_id or resolved_id == "-":
        resolved_id = "unknown"

    sanitized_details = _sanitize_json_value(
        jsonable_encoder(_sanitize_json_value(details if details is not None else {}))
    )

    return {
        "error": {
            "code": resolved_code,
            "message": message,
            "details": sanitized_details,
            "request_id": resolved_id,
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global FastAPI exception handlers returning the unified error envelope."""

    @app.exception_handler(AppException)
    async def handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
        req_id = _resolve_request_id(request)
        logger.warning(
            "Handled AppException code=%s status=%s message=%s",
            exc.code.value,
            exc.status_code,
            exc.message,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_envelope(
                exc.code,
                exc.message,
                details=exc.details,
                request_id=req_id,
            ),
            headers={"X-Request-ID": req_id} if req_id != "unknown" else None,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        req_id = _resolve_request_id(request)
        errors = _sanitize_json_value(jsonable_encoder(_sanitize_json_value(exc.errors())))
        return JSONResponse(
            status_code=422,
            content=build_error_envelope(
                ErrorCode.VALIDATION_ERROR,
                "Request validation failed.",
                details={"errors": errors},
                request_id=req_id,
            ),
            headers={"X-Request-ID": req_id} if req_id != "unknown" else None,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        req_id = _resolve_request_id(request)
        mapped_code = HTTP_STATUS_TO_ERROR_CODE.get(
            exc.status_code,
            ErrorCode.BAD_REQUEST if exc.status_code < 500 else ErrorCode.INTERNAL_SERVER_ERROR,
        )
        detail_msg = exc.detail if isinstance(exc.detail, str) else "HTTP request error."
        extra_details = exc.detail if isinstance(exc.detail, dict) else {}
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_envelope(
                mapped_code,
                detail_msg,
                details=extra_details,
                request_id=req_id,
            ),
            headers={"X-Request-ID": req_id} if req_id != "unknown" else None,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(request: Request, exc: Exception) -> JSONResponse:
        req_id = _resolve_request_id(request)
        logger.exception("Unhandled server exception on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_error_envelope(
                ErrorCode.INTERNAL_SERVER_ERROR,
                "An unexpected internal server error occurred.",
                details={},
                request_id=req_id,
            ),
            headers={"X-Request-ID": req_id} if req_id != "unknown" else None,
        )
