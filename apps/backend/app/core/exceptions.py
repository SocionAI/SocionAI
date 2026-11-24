"""
Centralized Exception Handling & RFC 7807 Problem Details Envelopes.
"""

from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import correlation_id_ctx, get_logger

logger = get_logger("exceptions")


class BasePlatformException(Exception):
    """Base exception for all domain and platform errors."""

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class ResourceNotFoundException(BasePlatformException):
    """Raised when an entity or resource is not found."""

    def __init__(
        self,
        resource_or_message: str = "Resource not found",
        resource_id: str | None = None,
        details: dict[str, Any] | None = None,
    ):
        if resource_id:
            msg = f"{resource_or_message} '{resource_id}' not found"
        elif "not found" in resource_or_message.lower():
            msg = resource_or_message
        else:
            msg = f"{resource_or_message} not found"

        super().__init__(
            message=msg,
            code="RESOURCE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details=details or {"resource": resource_or_message, "resource_id": resource_id},
        )


class ValidationException(BasePlatformException):
    """Raised when business logic validation fails."""

    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details=details,
        )


class ConflictException(BasePlatformException):
    """Raised when an entity or unique constraint conflict occurs."""

    def __init__(self, message: str = "Resource conflict", details: dict[str, Any] | None = None):
        super().__init__(
            message=message,
            code="CONFLICT_ERROR",
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class ForbiddenException(BasePlatformException):
    """Raised when caller lacks required authorization or entitlement."""

    def __init__(self, message: str = "Access forbidden", details: dict[str, Any] | None = None):
        super().__init__(
            message=message,
            code="FORBIDDEN_ERROR",
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Registers global exception handlers for FastAPI."""

    @app.exception_handler(BasePlatformException)
    async def platform_exception_handler(
        request: Request, exc: BasePlatformException
    ) -> JSONResponse:
        correlation_id = correlation_id_ctx.get() or "system"
        logger.warning(f"Platform Exception [{exc.code}]: {exc.message} | Path: {request.url.path}")
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                    "request_id": correlation_id,
                },
            },
        )

    @app.exception_handler(HTTPException)
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: HTTPException | StarletteHTTPException
    ) -> JSONResponse:
        correlation_id = correlation_id_ctx.get() or "system"
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {
                    "code": "HTTP_ERROR",
                    "message": str(exc.detail),
                    "details": {},
                    "request_id": correlation_id,
                },
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        correlation_id = correlation_id_ctx.get() or "system"
        raw_errors = exc.errors()
        logger.info(f"Request validation failure on {request.url.path}: {len(raw_errors)} errors")
        sanitized_errors = []
        for err in raw_errors:
            clean_err = dict(err)
            if "ctx" in clean_err and isinstance(clean_err["ctx"], dict):
                clean_err["ctx"] = {k: str(v) for k, v in clean_err["ctx"].items()}
            sanitized_errors.append(clean_err)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "success": False,
                "error": {
                    "code": "REQUEST_VALIDATION_ERROR",
                    "message": "Input validation failed",
                    "details": {"validation_errors": sanitized_errors},
                    "request_id": correlation_id,
                },
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        correlation_id = correlation_id_ctx.get() or "system"
        logger.exception(f"Unhandled Server Error on {request.url.path}: {str(exc)}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected error occurred while processing your request.",
                    "details": {},
                    "request_id": correlation_id,
                },
            },
        )
