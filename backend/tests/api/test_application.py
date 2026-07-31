"""API boundary tests for application setup, health, and public errors."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest
from app.api.dependencies.auth import ACCESS_COOKIE_NAME, CSRF_COOKIE_NAME
from app.api.routes.auth import (
    REFRESH_COOKIE_NAME,
)
from app.api.routes.auth import (
    get_service as get_authentication_service,
)
from app.api.routes.chat import (
    get_chat_stream_factory,
    serialize_sse_event,
    stream_sse_events,
)
from app.api.routes.conversations import get_service
from app.config import Settings
from app.core.auth import create_access_token
from app.db.models import Conversation, RefreshSession, User
from app.main import create_app
from app.schemas.chat import (
    DoneEventPayload,
    ErrorEventPayload,
    SseEventType,
    TokenEventPayload,
)
from app.services.authentication_service import AuthenticatedSession
from app.services.chat_service import ChatStreamEvent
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


def token_event(text: str) -> ChatStreamEvent:
    return ChatStreamEvent(
        event_type=SseEventType.TOKEN, payload=TokenEventPayload(text=text)
    )


async def event_stream(*events: ChatStreamEvent) -> AsyncIterator[ChatStreamEvent]:
    for event in events:
        yield event


async def test_chat_stream_returns_ordered_sse_frames(
    client: httpx.AsyncClient, app: FastAPI
) -> None:
    async def fake_stream(_request: object) -> AsyncIterator[ChatStreamEvent]:
        yield token_event("hello")
        yield token_event(" world")
        yield ChatStreamEvent(event_type=SseEventType.DONE, payload=DoneEventPayload())

    app.dependency_overrides[get_chat_stream_factory] = lambda: fake_stream
    try:
        async with client.stream(
            "POST",
            "/api/v1/chat/stream",
            json={"messages": [{"role": "user", "content": "Hi"}]},
        ) as response:
            body = b"".join([chunk async for chunk in response.aiter_bytes()]).decode()
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
    assert body == (
        'event: token\ndata: {"text":"hello"}\n\n'
        'event: token\ndata: {"text":" world"}\n\n'
        "event: done\ndata: {}\n\n"
    )


async def test_malformed_chat_request_returns_json_error_before_streaming(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post("/api/v1/chat/stream", json={"messages": []})

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "message": "The request is invalid.",
    }
    assert response.headers["content-type"].startswith("application/json")


async def test_conversation_routes_require_an_access_cookie(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/api/v1/conversations")

    assert response.status_code == 401
    assert response.json() == {
        "code": "http_error",
        "message": "Authentication is required.",
    }


async def test_conversation_routes_forward_the_verified_access_subject(
    client: httpx.AsyncClient, app: FastAPI
) -> None:
    owner_id = UUID("a7ea6a31-2872-4e99-aafb-7d0d4f4ee727")
    family_id = UUID("35d15d38-ca25-4a76-9bf0-0962d8230d07")
    settings = Settings(
        _env_file=None,
        auth_jwt_secret="x" * 32,
        auth_trusted_origins=("http://testserver",),
    )
    app.state.settings = settings
    recorded: list[UUID] = []

    class FakeConversationService:
        async def list(self, received_owner_id: UUID) -> list[Conversation]:
            recorded.append(received_owner_id)
            return []

    async def fake_service() -> AsyncIterator[FakeConversationService]:
        yield FakeConversationService()

    app.dependency_overrides[get_service] = fake_service
    try:
        response = await client.get(
            "/api/v1/conversations",
            cookies={
                ACCESS_COOKIE_NAME: create_access_token(
                    user_id=owner_id, family_id=family_id, settings=settings
                )
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == []
    assert recorded == [owner_id]


async def test_conversation_write_requires_a_matching_csrf_token(
    client: httpx.AsyncClient, app: FastAPI
) -> None:
    owner_id = UUID("a7ea6a31-2872-4e99-aafb-7d0d4f4ee727")
    family_id = UUID("35d15d38-ca25-4a76-9bf0-0962d8230d07")
    settings = Settings(
        _env_file=None,
        auth_jwt_secret="x" * 32,
        auth_trusted_origins=("http://testserver",),
    )
    app.state.settings = settings

    response = await client.post(
        "/api/v1/conversations",
        json={},
        cookies={
            ACCESS_COOKIE_NAME: create_access_token(
                user_id=owner_id, family_id=family_id, settings=settings
            ),
            CSRF_COOKIE_NAME: "csrf-cookie",
        },
    )

    assert response.status_code == 403
    assert response.json() == {"code": "http_error", "message": "Request failed."}


async def test_registration_rejects_an_untrusted_origin_before_service_access(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        headers={"Origin": "https://untrusted.example"},
        json={"email": "person@example.test", "password": "long-enough-password"},
    )

    assert response.status_code == 403
    assert response.json() == {"code": "http_error", "message": "Request failed."}


async def test_registration_sets_http_only_auth_cookies(
    client: httpx.AsyncClient, app: FastAPI
) -> None:
    user_id = UUID("a7ea6a31-2872-4e99-aafb-7d0d4f4ee727")
    family_id = UUID("35d15d38-ca25-4a76-9bf0-0962d8230d07")
    settings = Settings(
        _env_file=None,
        auth_jwt_secret="x" * 32,
        auth_trusted_origins=("http://testserver",),
    )
    app.state.settings = settings
    user = User(id=user_id, email="person@example.test", password_hash="not-returned")
    refresh_session = RefreshSession(
        id=UUID("22222222-2222-4222-8222-222222222222"),
        user_id=user_id,
        family_id=family_id,
        token_digest="x" * 64,
        parent_id=None,
        idle_expires_at=datetime.now(UTC) + timedelta(days=14),
        absolute_expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    refresh_session.created_at = datetime.now(UTC)

    class FakeAuthenticationService:
        async def register(self, **_kwargs: object) -> AuthenticatedSession:
            return AuthenticatedSession(user, refresh_session, "refresh-secret")

    async def fake_service() -> AsyncIterator[FakeAuthenticationService]:
        yield FakeAuthenticationService()

    app.dependency_overrides[get_authentication_service] = fake_service
    try:
        response = await client.post(
            "/api/v1/auth/register",
            headers={"Origin": "http://testserver"},
            json={"email": "person@example.test", "password": "long-enough-password"},
        )
    finally:
        app.dependency_overrides.clear()

    set_cookies = response.headers.get_list("set-cookie")
    assert response.status_code == 201
    assert response.json() == {"id": str(user_id), "email": user.email}
    assert any(
        ACCESS_COOKIE_NAME in value and "HttpOnly" in value for value in set_cookies
    )
    assert any(
        REFRESH_COOKIE_NAME in value and "HttpOnly" in value for value in set_cookies
    )
    assert any(
        CSRF_COOKIE_NAME in value and "HttpOnly" not in value for value in set_cookies
    )
    assert any(
        "Path=/api/v1" in value for value in set_cookies if ACCESS_COOKIE_NAME in value
    )
    assert any(
        "Path=/api/v1/auth/refresh" in value
        for value in set_cookies
        if REFRESH_COOKIE_NAME in value
    )


async def test_refresh_with_no_cookie_returns_safe_unauthenticated_error(
    client: httpx.AsyncClient, app: FastAPI
) -> None:
    app.state.settings = Settings(
        _env_file=None,
        postgres_url="postgresql+asyncpg://unused:unused@127.0.0.1:1/unused",
        auth_jwt_secret="x" * 32,
        auth_trusted_origins=("http://testserver",),
    )

    response = await client.post(
        "/api/v1/auth/refresh", headers={"Origin": "http://testserver"}
    )

    assert response.status_code == 401
    assert response.json() == {
        "code": "http_error",
        "message": "Authentication is required.",
    }


async def test_chat_service_error_is_an_sse_error_without_done(
    client: httpx.AsyncClient, app: FastAPI
) -> None:
    async def fake_stream(_request: object) -> AsyncIterator[ChatStreamEvent]:
        yield ChatStreamEvent(
            event_type=SseEventType.ERROR,
            payload=ErrorEventPayload(code="chat_stream_failed", message="Try again."),
        )

    app.dependency_overrides[get_chat_stream_factory] = lambda: fake_stream
    try:
        response = await client.post(
            "/api/v1/chat/stream",
            json={"messages": [{"role": "user", "content": "Hi"}]},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    expected_frame = (
        'event: error\ndata: {"code":"chat_stream_failed","message":"Try again."}\n\n'
    )
    assert response.text == expected_frame


async def test_sse_helper_stops_before_yielding_after_disconnect() -> None:
    async def disconnected() -> bool:
        return True

    frames = [
        frame
        async for frame in stream_sse_events(
            event_stream(token_event("must not be sent")), disconnected
        )
    ]

    assert frames == []


async def test_sse_helper_closes_a_stream_after_a_disconnect() -> None:
    closed = False

    async def closable_stream() -> AsyncIterator[ChatStreamEvent]:
        nonlocal closed
        try:
            yield token_event("must not be sent")
        finally:
            closed = True

    async def disconnected() -> bool:
        return True

    frames = [
        frame async for frame in stream_sse_events(closable_stream(), disconnected)
    ]

    assert frames == []
    assert closed is True


async def test_sse_helper_propagates_cancellation_without_an_error_frame() -> None:
    async def cancelled_stream() -> AsyncIterator[ChatStreamEvent]:
        raise asyncio.CancelledError
        yield token_event("unreachable")

    async def connected() -> bool:
        return False

    with pytest.raises(asyncio.CancelledError):
        _ = [frame async for frame in stream_sse_events(cancelled_stream(), connected)]


def test_sse_frame_escapes_embedded_newlines() -> None:
    assert serialize_sse_event(token_event("first\nsecond")) == (
        'event: token\ndata: {"text":"first\\nsecond"}\n\n'
    )
