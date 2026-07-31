"""HTTP and SSE boundary for the in-memory chat feature."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator, AsyncIterator, Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.schemas.chat import ChatRequest
from app.services.chat_service import ChatStreamEvent, stream_chat

router = APIRouter(tags=["chat"])

type ChatStreamFactory = Callable[[ChatRequest], AsyncIterator[ChatStreamEvent]]
type DisconnectCheck = Callable[[], Awaitable[bool]]


def get_chat_stream_factory() -> ChatStreamFactory:
    """Provide the production stream lazily so tests can override it."""

    return stream_chat


def serialize_sse_event(event: ChatStreamEvent) -> str:
    """Encode one typed event as a complete SSE frame.

    ``json.dumps`` escapes embedded newlines, so client content cannot break the
    one-event-per-frame protocol.
    """

    payload = json.dumps(
        event.payload.model_dump(),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return f"event: {event.event_type}\ndata: {payload}\n\n"


async def stream_sse_events(
    stream: AsyncIterator[ChatStreamEvent],
    is_disconnected: DisconnectCheck,
) -> AsyncIterator[str]:
    """Stop before emitting an event once the browser has disconnected.

    Explicitly close async generators on disconnect. Conversation streams use
    their ``finally`` blocks to persist an unfinished assistant draft as
    ``interrupted``; returning without ``aclose`` would leave it ``streaming``.
    """

    try:
        async for event in stream:
            if await is_disconnected():
                return
            yield serialize_sse_event(event)
    except asyncio.CancelledError:
        # The ASGI server owns cancellation; never convert it to an SSE error.
        raise
    finally:
        if isinstance(stream, AsyncGenerator):
            await stream.aclose()


@router.post("/chat/stream")
async def stream_chat_response(
    request: Request,
    chat_request: ChatRequest,
    stream_factory: Annotated[ChatStreamFactory, Depends(get_chat_stream_factory)],
) -> StreamingResponse:
    """Validate a request, then relay the service's typed events as SSE."""

    return StreamingResponse(
        stream_sse_events(stream_factory(chat_request), request.is_disconnected),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
