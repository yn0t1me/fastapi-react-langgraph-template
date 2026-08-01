"""Database-free lifecycle tests for durable conversation streaming."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from app.db.models import Conversation, Message
from app.schemas.chat import SseEventType
from app.services.conversation_service import (
    ConversationNotFoundError,
    ConversationService,
)
from langchain_core.messages import AIMessageChunk


class FakeRepository:
    def __init__(self, conversation: Conversation | None) -> None:
        self.conversation = conversation
        self.commits = 0
        self.updated: list[tuple[Message, str, str]] = []

    async def create_conversation(self, owner_id: UUID) -> Conversation:
        return Conversation(owner_id=owner_id)

    async def list_conversations(self, owner_id: UUID) -> list[Conversation]:
        return []

    async def get_conversation(
        self, owner_id: UUID, conversation_id: UUID
    ) -> Conversation | None:
        if self.conversation is not None and self.conversation.id == conversation_id:
            return self.conversation
        return None

    async def delete_conversation(self, owner_id: UUID, conversation_id: UUID) -> bool:
        return self.conversation is not None and self.conversation.id == conversation_id

    async def add_message(
        self,
        owner_id: UUID,
        conversation_id: UUID,
        *,
        role: str,
        status: str,
        content: str,
    ) -> Message | None:
        conversation = await self.get_conversation(owner_id, conversation_id)
        if conversation is None:
            return None
        message = Message(
            conversation_id=conversation_id, role=role, status=status, content=content
        )
        conversation.messages.append(message)
        return message

    async def update_message(
        self, message: Message, *, content: str, status: str
    ) -> None:
        message.content, message.status = content, status
        self.updated.append((message, content, status))

    async def commit(self) -> None:
        self.commits += 1


class FakeGraph:
    def __init__(self, items: list[object]) -> None:
        self.items = items
        self.input: object | None = None
        self.config: object | None = None

    async def astream(
        self,
        input: object,
        config: object | None = None,
        *,
        stream_mode: str | list[str] | None = None,
        **kwargs: object,
    ) -> AsyncIterator[object]:
        del stream_mode, kwargs
        self.input, self.config = input, config
        for item in self.items:
            yield item


class FakeObservation:
    def __init__(self) -> None:
        self.correlation_id = "test-correlation-id"
        self.callbacks: list[object] = [object()]
        self.completions: list[dict[str, object]] = []

    def complete(self, **kwargs: object) -> None:
        self.completions.append(kwargs)


class FakeObservability:
    def __init__(self) -> None:
        self.observations: list[FakeObservation] = []
        self.execution_args: list[dict[str, object]] = []
        self.flushes = 0

    def start_execution(self, **kwargs: object) -> FakeObservation:
        self.execution_args.append(kwargs)
        observation = FakeObservation()
        self.observations.append(observation)
        return observation

    def flush(self) -> None:
        self.flushes += 1


def conversation() -> Conversation:
    value = Conversation(
        owner_id=uuid4(), id=uuid4(), thread_id=uuid4(), title="New conversation"
    )
    value.created_at = value.updated_at = datetime.now(UTC)
    return value


async def test_new_turn_persists_title_user_draft_and_completed_text() -> None:
    stored = conversation()
    repository = FakeRepository(stored)
    graph = FakeGraph(
        [(AIMessageChunk(content="Hello"), {}), (AIMessageChunk(content="!"), {})]
    )
    observability = FakeObservability()
    service = ConversationService(  # type: ignore[arg-type]
        repository, object(), lambda _saver: graph, observability
    )

    events = [
        event
        async for event in service.stream_new_turn(uuid4(), stored.id, "First question")
    ]

    assert [event.event_type for event in events] == [
        SseEventType.TOKEN,
        SseEventType.TOKEN,
        SseEventType.DONE,
    ]
    assert stored.title == "First question"
    assert [
        (message.role, message.status, message.content) for message in stored.messages
    ] == [
        ("user", "complete", "First question"),
        ("assistant", "complete", "Hello!"),
    ]
    assert graph.input is not None
    assert graph.config == {
        "configurable": {"thread_id": str(stored.thread_id)},
        "recursion_limit": 12,
        "callbacks": observability.observations[0].callbacks,
    }
    assert observability.execution_args[0]["execution_kind"] == "chat"
    assert observability.observations[0].completions[0]["outcome"] == "completed"
    assert observability.flushes == 1


async def test_cancelled_turn_retains_partial_draft_as_interrupted() -> None:
    stored = conversation()
    repository = FakeRepository(stored)

    class CancelledGraph(FakeGraph):
        async def astream(
            self, *args: object, **kwargs: object
        ) -> AsyncIterator[object]:
            yield (AIMessageChunk(content="partial"), {})
            raise asyncio.CancelledError

    service = ConversationService(  # type: ignore[arg-type]
        repository, object(), lambda _saver: CancelledGraph([]), FakeObservability()
    )  # type: ignore[arg-type]
    with pytest.raises(asyncio.CancelledError):
        _ = [
            event
            async for event in service.stream_new_turn(uuid4(), stored.id, "Question")
        ]

    assert stored.messages[-1].status == "interrupted"
    assert stored.messages[-1].content == "partial"


async def test_closed_turn_retains_partial_draft_as_interrupted() -> None:
    stored = conversation()
    repository = FakeRepository(stored)

    class WaitingGraph(FakeGraph):
        async def astream(
            self, *args: object, **kwargs: object
        ) -> AsyncIterator[object]:
            yield (AIMessageChunk(content="partial"), {})
            await asyncio.Event().wait()

    service = ConversationService(  # type: ignore[arg-type]
        repository, object(), lambda _saver: WaitingGraph([]), FakeObservability()
    )
    stream = service.stream_new_turn(uuid4(), stored.id, "Question")

    first_event = await anext(stream)
    assert first_event.event_type is SseEventType.TOKEN
    await stream.aclose()

    assert stored.messages[-1].status == "interrupted"
    assert stored.messages[-1].content == "partial"


async def test_resume_uses_resume_observation_and_preserves_thread_config() -> None:
    stored = conversation()
    stored.messages.append(
        Message(
            conversation_id=stored.id,
            role="assistant",
            status="interrupted",
            content="partial",
        )
    )
    repository = FakeRepository(stored)
    graph = FakeGraph([(AIMessageChunk(content="continued"), {})])
    observability = FakeObservability()
    service = ConversationService(  # type: ignore[arg-type]
        repository, object(), lambda _saver: graph, observability
    )

    events = [
        event async for event in service.stream_resume(stored.owner_id, stored.id)
    ]

    assert [event.event_type for event in events] == [
        SseEventType.TOKEN,
        SseEventType.DONE,
    ]
    assert graph.input is None
    assert graph.config == {
        "configurable": {"thread_id": str(stored.thread_id)},
        "recursion_limit": 12,
        "callbacks": observability.observations[0].callbacks,
    }
    assert observability.execution_args[0]["execution_kind"] == "resume"
    assert observability.observations[0].completions[0]["outcome"] == "completed"


async def test_foreign_conversation_is_not_found() -> None:
    service = ConversationService(
        FakeRepository(None),
        object(),
        lambda _saver: FakeGraph([]),
        FakeObservability(),
    )  # type: ignore[arg-type]

    with pytest.raises(ConversationNotFoundError):
        await service.get(uuid4(), uuid4())
