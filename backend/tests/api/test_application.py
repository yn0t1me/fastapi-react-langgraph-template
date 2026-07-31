"""API boundary tests for application setup, health, and public errors."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import httpx
import pytest
from app.api.routes.chat import (
    get_chat_stream_factory,
    serialize_sse_event,
    stream_sse_events,
)
from app.api.routes.conversations import get_service
from app.config import Settings
from app.db.models import Conversation
from app.main import create_app
from app.schemas.chat import (
    DoneEventPayload,
    ErrorEventPayload,
    SseEventType,
    TokenEventPayload,
)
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


async def test_conversation_routes_reject_a_non_uuid_local_owner_id(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get(
        "/api/v1/conversations", headers={"X-Local-Owner-Id": "not-a-uuid"}
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "http_error",
        "message": "The request is invalid.",
    }


async def test_conversation_routes_forward_a_canonical_owner_id(
    client: httpx.AsyncClient, app: FastAPI
) -> None:
    owner_id = "a7ea6a31-2872-4e99-aafb-7d0d4f4ee727"
    recorded: list[str] = []

    class FakeConversationService:
        async def list(self, received_owner_id: str) -> list[Conversation]:
            recorded.append(received_owner_id)
            return []

    async def fake_service() -> AsyncIterator[FakeConversationService]:
        yield FakeConversationService()

    app.dependency_overrides[get_service] = fake_service
    try:
        response = await client.get(
            "/api/v1/conversations", headers={"X-Local-Owner-Id": owner_id.upper()}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == []
    assert recorded == [owner_id]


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
