"""API boundary tests for application setup, health, and public errors."""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest
from app.config import Settings
from app.main import create_app
from fastapi import FastAPI, HTTPException, Query


@pytest.fixture
def app() -> FastAPI:
    """Create a provider-free app that never reads a developer's local .env file."""

    return create_app(Settings(_env_file=None))


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """Exercise the app in-process through HTTPX's ASGI transport."""

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as client:
        yield client


async def test_health_is_available_without_provider_credentials(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_not_found_uses_public_error_envelope(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/missing")

    assert response.status_code == 404
    assert response.json() == {
        "code": "not_found",
        "message": "The requested resource was not found.",
    }


async def test_known_http_error_uses_public_error_envelope(
    client: httpx.AsyncClient, app: FastAPI
) -> None:
    @app.get("/test-only/forbidden")
    async def forbidden() -> None:
        raise HTTPException(status_code=403, detail="Access is forbidden.")

    response = await client.get("/test-only/forbidden")

    assert response.status_code == 403
    assert response.json() == {
        "code": "http_error",
        "message": "Access is forbidden.",
    }


async def test_validation_error_uses_public_error_envelope(
    client: httpx.AsyncClient, app: FastAPI
) -> None:
    @app.get("/test-only/validated")
    async def validated(required_value: int = Query()) -> dict[str, int]:
        return {"required_value": required_value}

    response = await client.get("/test-only/validated")

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "message": "The request is invalid.",
    }
