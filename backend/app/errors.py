"""Application exceptions and global JSON error handlers."""

from __future__ import annotations

from typing import Any

from flask import Flask
from werkzeug.exceptions import HTTPException

from app.utils.responses import error_response


class APIError(Exception):
    """Base structured exception converted cleanly to a JSON API error."""

    status_code = 400
    error_code = "API_ERROR"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details


class ValidationError(APIError):
    status_code = 400
    error_code = "VALIDATION_ERROR"


class AuthenticationError(APIError):
    status_code = 401
    error_code = "AUTHENTICATION_REQUIRED"


class AuthorizationError(APIError):
    status_code = 403
    error_code = "FORBIDDEN"


class NotFoundError(APIError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(APIError):
    status_code = 409
    error_code = "CONFLICT"


class PayloadTooLargeError(APIError):
    status_code = 413
    error_code = "PAYLOAD_TOO_LARGE"


class RateLimitError(APIError):
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"


class ServiceUnavailableError(APIError):
    status_code = 503
    error_code = "SERVICE_UNAVAILABLE"


def register_error_handlers(app: Flask) -> None:
    """Attach standardized JSON error handlers for API and HTTP errors."""

    @app.errorhandler(APIError)
    def handle_api_error(exc: APIError):
        return error_response(
            code=exc.error_code,
            message=exc.message,
            status_code=exc.status_code,
            details=exc.details,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        code = (exc.name or "HTTP_ERROR").upper().replace(" ", "_")
        return error_response(
            code=code,
            message=exc.description or "Request could not be processed.",
            status_code=exc.code or 500,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_exception(exc: Exception):
        app.logger.exception("Unhandled server exception: %s", type(exc).__name__)
        return error_response(
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal error occurred.",
            status_code=500,
        )
