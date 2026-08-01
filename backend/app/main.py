"""FastAPI application factory and shared HTTP configuration."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_v1_router
from app.config import Settings, get_settings
from app.core.auth import validate_auth_settings
from app.core.errors import http_exception_handler, request_validation_exception_handler
from app.core.logging import configure_logging
from app.core.observability import Observability


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API without requiring a configured model provider at startup."""

    application_settings = settings if settings is not None else get_settings()
    if application_settings.app_environment == "production":
        validate_auth_settings(application_settings)
    configure_logging(application_settings)

    app = FastAPI(title="FastAPI LangGraph Template", version="0.1.0")
    app.state.settings = application_settings
    app.state.observability = Observability(application_settings)
    app.add_exception_handler(
        RequestValidationError, request_validation_exception_handler
    )
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.include_router(api_v1_router)
    return app


app = create_app()
