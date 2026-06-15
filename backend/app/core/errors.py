"""Domain errors and FastAPI exception handlers.

Domain code raises typed ``AppError`` subclasses; the API layer maps them to
clean JSON responses with stable error codes.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base class for expected, mappable application errors."""

    status_code: int = 400
    code: str = "app_error"

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ValidationAppError(AppError):
    status_code = 422
    code = "validation_error"


class RepositoryRejectedError(AppError):
    """Repository URL failed an intake guardrail (host, size, scheme)."""

    status_code = 400
    code = "repository_rejected"


class BudgetExceededError(AppError):
    """A token / cost / runtime budget was exceeded."""

    status_code = 402
    code = "budget_exceeded"


class SandboxError(AppError):
    status_code = 500
    code = "sandbox_error"


def _error_payload(code: str, message: str, details: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content=_error_payload("internal_error", "An unexpected error occurred."),
        )
