import logging
import re

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

_STATUS_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "UNPROCESSABLE_ENTITY",
    429: "TOO_MANY_REQUESTS",
    503: "SERVICE_UNAVAILABLE",
}


def _error_code(status_code: int, detail: str) -> str:
    """Build a stable, machine-readable code from a public error message."""
    slug = re.sub(r"[^A-Z0-9]+", "_", detail.upper()).strip("_")
    if slug:
        return slug
    return _STATUS_CODES.get(status_code, "HTTP_ERROR")


def _error_response(status_code: int, detail: str, code: str | None = None, headers=None):
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "code": code or _error_code(status_code, detail)},
        headers=headers,
    )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(_: Request, exc: StarletteHTTPException):
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return _error_response(exc.status_code, detail, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, __: RequestValidationError):
        return _error_response(422, "Invalid request data", "VALIDATION_ERROR")

    @app.exception_handler(SQLAlchemyError)
    async def handle_database_error(request: Request, exc: SQLAlchemyError):
        logger.exception("Database error while handling %s %s", request.method, request.url.path, exc_info=exc)
        return _error_response(500, "Internal server error", "INTERNAL_SERVER_ERROR")

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.exception("Unhandled error while handling %s %s", request.method, request.url.path, exc_info=exc)
        return _error_response(500, "Internal server error", "INTERNAL_SERVER_ERROR")
