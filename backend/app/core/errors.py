"""Public error contracts and exception handlers for the HTTP API."""

from __future__ import annotations

from typing import Final

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

VALIDATION_ERROR_CODE: Final = "validation_error"
NOT_FOUND_ERROR_CODE: Final = "not_found"
HTTP_ERROR_CODE: Final = "http_error"


class ErrorResponse(BaseModel):
    """Stable, safe error payload returned to API clients."""

    code: str
    message: str


async def request_validation_exception_handler(
    _request: Request, _exception: Exception
) -> JSONResponse:
    """Hide FastAPI's validation internals behind the public error envelope."""

    return _error_response(
        status_code=422,
        code=VALIDATION_ERROR_CODE,
        message="The request is invalid.",
    )


async def http_exception_handler(
    _request: Request, exception: Exception
) -> JSONResponse:
    """Return safe, stable errors for explicit and framework HTTP failures."""

    status_code = _http_status_code(exception)
    if status_code == 404:
        return _error_response(
            status_code=404,
            code=NOT_FOUND_ERROR_CODE,
            message="The requested resource was not found.",
        )

    return _error_response(
        status_code=status_code,
        code=HTTP_ERROR_CODE,
        message=_http_error_message(exception),
    )


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    """Serialize a validated error response without framework-specific fields."""

    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(code=code, message=message).model_dump(),
    )


def _http_status_code(exception: Exception) -> int:
    """Read Starlette's status field without exposing framework types publicly."""

    status_code = getattr(exception, "status_code", 500)
    return status_code if isinstance(status_code, int) else 500


def _http_error_message(exception: Exception) -> str:
    """Use textual details only; complex details may expose internal structures."""

    detail = getattr(exception, "detail", None)
    return detail if isinstance(detail, str) else "Request failed."
