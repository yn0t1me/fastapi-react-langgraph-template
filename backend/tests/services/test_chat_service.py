"""Tests for graph-to-public-event chat stream adaptation."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import pytest
from app.graphs.chat_agent import ProviderConfigurationError
from app.schemas.chat import ChatRequest, SseEventType
from app.services.chat_service import (
    CHAT_STREAM_ERROR_CODE,
    GRAPH_RECURSION_LIMIT,
    PROVIDER_CONFIGURATION_ERROR_CODE,
    AsyncChatGraph,
    ChatStreamEvent,
    stream_chat,
    to_langchain_messages,
)
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage


class FakeGraph:
    """Records the service's graph call while yielding scripted stream items."""

    def __init__(self, items: list[object]) -> None:
        self.items = items
        self.input: object | None = None
        self.config: object | None = None
        self.stream_mode: str | list[str] | None = None

    async def astream(
        self,
        input: object,
        config: object | None = None,
        *,
        stream_mode: str | list[str] | None = None,
        **kwargs: object,
    ) -> AsyncIterator[object]:
        del kwargs
        self.input = input
        self.config = config
        self.stream_mode = stream_mode
        for item in self.items:
            yield item


class FailingGraph:
    async def astream(
        self,
        input: object,
        config: object | None = None,
        *,
        stream_mode: str | list[str] | None = None,
        **kwargs: object,
    ) -> AsyncIterator[object]:
        del input, config, stream_mode, kwargs
        raise RuntimeError("provider response should never reach a client")
        yield  # pragma: no cover


class CancelledGraph:
    async def astream(
        self,
        input: object,
        config: object | None = None,
        *,
        stream_mode: str | list[str] | None = None,
        **kwargs: object,
    ) -> AsyncIterator[object]:
        del input, config, stream_mode, kwargs
        raise asyncio.CancelledError
        yield  # pragma: no cover


def request() -> ChatRequest:
    return ChatRequest.model_validate(
        {
            "messages": [
                {"role": "user", "content": "First question"},
                {"role": "assistant", "content": "First answer"},
                {"role": "user", "content": "Second question"},
            ]
        }
    )


def test_message_conversion_preserves_role_and_order() -> None:
    messages = to_langchain_messages(request())

    assert [type(message) for message in messages] == [
        HumanMessage,
        AIMessage,
        HumanMessage,
    ]
    assert [message.content for message in messages] == [
        "First question",
        "First answer",
        "Second question",
    ]


async def test_stream_yields_tokens_then_done_and_passes_recursion_limit() -> None:
    graph = FakeGraph(
        [(AIMessageChunk(content="Hello"), {}), (AIMessageChunk(content="!"), {})]
    )

    events = [
        event async for event in stream_chat(request(), graph_factory=lambda: graph)
    ]

    assert [(event.event_type, event.payload.model_dump()) for event in events] == [
        (SseEventType.TOKEN, {"text": "Hello"}),
        (SseEventType.TOKEN, {"text": "!"}),
        (SseEventType.DONE, {}),
    ]
    assert graph.config == {"recursion_limit": GRAPH_RECURSION_LIMIT}
    assert graph.stream_mode == "messages"


async def test_stream_never_exposes_tool_message_content() -> None:
    graph = FakeGraph(
        [
            (ToolMessage(content="secret tool result", tool_call_id="call-1"), {}),
            (AIMessageChunk(content="Safe response"), {}),
        ]
    )

    events = [
        event async for event in stream_chat(request(), graph_factory=lambda: graph)
    ]

    assert [(event.event_type, event.payload.model_dump()) for event in events] == [
        (SseEventType.TOKEN, {"text": "Safe response"}),
        (SseEventType.DONE, {}),
    ]


async def test_provider_configuration_failure_is_a_safe_error_without_done() -> None:
    def failing_factory() -> AsyncChatGraph:
        raise ProviderConfigurationError("TEMPLATE_OPENAI_API_KEY=test-key")

    events = [
        event async for event in stream_chat(request(), graph_factory=failing_factory)
    ]

    assert _event_types(events) == [SseEventType.ERROR]
    assert events[0].payload.model_dump()["code"] == PROVIDER_CONFIGURATION_ERROR_CODE
    assert "test-key" not in events[0].payload.model_dump()["message"]


async def test_graph_failure_is_a_safe_error_without_done() -> None:
    events = [
        event async for event in stream_chat(request(), graph_factory=FailingGraph)
    ]

    assert _event_types(events) == [SseEventType.ERROR]
    assert events[0].payload.model_dump()["code"] == CHAT_STREAM_ERROR_CODE
    assert "provider response" not in events[0].payload.model_dump()["message"]


async def test_cancellation_propagates() -> None:
    with pytest.raises(asyncio.CancelledError):
        _ = [
            event
            async for event in stream_chat(request(), graph_factory=CancelledGraph)
        ]


def _event_types(events: list[ChatStreamEvent]) -> list[SseEventType]:
    return [event.event_type for event in events]
