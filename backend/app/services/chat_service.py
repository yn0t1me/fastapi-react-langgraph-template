"""Provider-independent adaptation from chat requests to graph stream events."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import dataclass
from typing import Final, Protocol

from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage

from app.core.logging import APPLICATION_LOGGER_NAME
from app.graphs.chat_agent import (
    ProviderConfigurationError,
    build_chat_graph,
    create_chat_model,
)
from app.schemas.chat import (
    ChatRequest,
    ChatRole,
    DoneEventPayload,
    ErrorEventPayload,
    SseEventType,
    TokenEventPayload,
)

GRAPH_RECURSION_LIMIT: Final = 12
PROVIDER_CONFIGURATION_ERROR_CODE: Final = "provider_configuration_error"
CHAT_STREAM_ERROR_CODE: Final = "chat_stream_failed"
PROVIDER_CONFIGURATION_ERROR_MESSAGE: Final = (
    "Chat is not configured. Please contact the application owner."
)
CHAT_STREAM_ERROR_MESSAGE: Final = "Unable to generate a response right now."

logger = logging.getLogger(APPLICATION_LOGGER_NAME)

ChatEventPayload = TokenEventPayload | ErrorEventPayload | DoneEventPayload


@dataclass(frozen=True)
class ChatStreamEvent:
    """A typed internal event that the API layer later serializes as SSE."""

    event_type: SseEventType
    payload: ChatEventPayload


class AsyncChatGraph(Protocol):
    """The small asynchronous graph surface the service needs."""

    def astream(
        self,
        input: object,
        config: object | None = None,
        *,
        stream_mode: str | Sequence[str] | None = None,
        **kwargs: object,
    ) -> AsyncIterator[object]: ...


ChatGraphFactory = Callable[[], AsyncChatGraph]


def to_langchain_messages(request: ChatRequest) -> list[BaseMessage]:
    """Map the validated browser history to LangChain messages in order."""

    messages: list[BaseMessage] = []
    for message in request.messages:
        if message.role is ChatRole.USER:
            messages.append(HumanMessage(content=message.content))
        else:
            messages.append(AIMessage(content=message.content))
    return messages


def create_chat_graph() -> AsyncChatGraph:
    """Build the production graph lazily, after request validation succeeds."""

    return build_chat_graph(create_chat_model())  # type: ignore[arg-type, return-value]


async def stream_chat(
    request: ChatRequest,
    *,
    graph_factory: ChatGraphFactory = create_chat_graph,
) -> AsyncIterator[ChatStreamEvent]:
    """Yield client-safe token/error/done events from an injected graph stream.

    The HTTP route owns SSE framing. This service deliberately exposes only text
    from AI messages, never tool calls or tool output.
    """

    messages = to_langchain_messages(request)
    try:
        graph = graph_factory()
        async for stream_item in graph.astream(
            {"messages": messages},
            config={"recursion_limit": GRAPH_RECURSION_LIMIT},
            stream_mode="messages",
        ):
            text = _extract_ai_text(stream_item)
            if text is not None:
                yield ChatStreamEvent(
                    event_type=SseEventType.TOKEN,
                    payload=TokenEventPayload(text=text),
                )
    except asyncio.CancelledError:
        raise
    except ProviderConfigurationError:
        logger.exception("chat_stream_provider_configuration_failed")
        yield _error_event(
            PROVIDER_CONFIGURATION_ERROR_CODE,
            PROVIDER_CONFIGURATION_ERROR_MESSAGE,
        )
        return
    except Exception:
        logger.exception("chat_stream_failed")
        yield _error_event(CHAT_STREAM_ERROR_CODE, CHAT_STREAM_ERROR_MESSAGE)
        return

    yield ChatStreamEvent(event_type=SseEventType.DONE, payload=DoneEventPayload())


def _extract_ai_text(stream_item: object) -> str | None:
    """Return text from a LangGraph ``messages`` stream item, if it is safe.

    ``astream(..., stream_mode='messages')`` yields ``(message, metadata)``.
    Accepting a bare message keeps the adapter easy to test without changing the
    production contract. ToolMessage content and tool-call-only AI chunks stay
    private because neither qualifies as an AI text increment.
    """

    message = _message_from_stream_item(stream_item)
    if not isinstance(message, AIMessage | AIMessageChunk):
        return None
    return (
        message.content
        if isinstance(message.content, str) and message.content
        else None
    )


def _message_from_stream_item(stream_item: object) -> BaseMessage | None:
    if isinstance(stream_item, BaseMessage):
        return stream_item
    if (
        isinstance(stream_item, tuple)
        and len(stream_item) == 2
        and isinstance(stream_item[0], BaseMessage)
    ):
        return stream_item[0]
    return None


def _error_event(code: str, message: str) -> ChatStreamEvent:
    return ChatStreamEvent(
        event_type=SseEventType.ERROR,
        payload=ErrorEventPayload(code=code, message=message),
    )
