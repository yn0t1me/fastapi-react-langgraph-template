"""Owner-scoped conversation operations and durable streaming lifecycle."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator, AsyncIterator, Callable, Sequence
from typing import Final
from uuid import UUID

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.core.logging import APPLICATION_LOGGER_NAME
from app.core.observability import Observability
from app.db.checkpointer import delete_checkpoint_thread, thread_config
from app.db.models import Conversation, Message
from app.db.repositories import ConversationRepository
from app.graphs.chat_agent import ProviderConfigurationError
from app.schemas.chat import (
    DoneEventPayload,
    ErrorEventPayload,
    SseEventType,
    TokenEventPayload,
)
from app.services.chat_service import (
    CHAT_STREAM_ERROR_CODE,
    CHAT_STREAM_ERROR_MESSAGE,
    GRAPH_RECURSION_LIMIT,
    PROVIDER_CONFIGURATION_ERROR_CODE,
    PROVIDER_CONFIGURATION_ERROR_MESSAGE,
    AsyncChatGraph,
    ChatStreamEvent,
    _extract_ai_text,
)

logger = logging.getLogger(APPLICATION_LOGGER_NAME)
STREAM_FLUSH_SECONDS: Final = 0.5
STREAM_FLUSH_CHARACTERS: Final = 256

ChatGraphFactory = Callable[[AsyncPostgresSaver], AsyncChatGraph]


class ConversationNotFoundError(LookupError):
    """Represents an absent or foreign owner-scoped conversation identically."""


class ConversationService:
    """Coordinates application persistence with an explicit durable graph saver."""

    def __init__(
        self,
        repository: ConversationRepository,
        saver: AsyncPostgresSaver,
        graph_factory: ChatGraphFactory,
        observability: Observability,
    ) -> None:
        self._repository = repository
        self._saver = saver
        self._graph_factory = graph_factory
        self._observability = observability

    async def create(self, owner_id: UUID) -> Conversation:
        conversation = await self._repository.create_conversation(owner_id)
        await self._repository.commit()
        return conversation

    async def list(self, owner_id: UUID) -> Sequence[Conversation]:
        return await self._repository.list_conversations(owner_id)

    async def get(self, owner_id: UUID, conversation_id: UUID) -> Conversation:
        conversation = await self._repository.get_conversation(
            owner_id, conversation_id
        )
        if conversation is None:
            raise ConversationNotFoundError
        return conversation

    async def delete(self, owner_id: UUID, conversation_id: UUID) -> None:
        conversation = await self.get(owner_id, conversation_id)
        deleted = await self._repository.delete_conversation(owner_id, conversation.id)
        if not deleted:
            raise ConversationNotFoundError
        await self._repository.commit()
        await delete_checkpoint_thread(self._saver, conversation.thread_id)

    async def stream_new_turn(
        self, owner_id: UUID, conversation_id: UUID, content: str
    ) -> AsyncIterator[ChatStreamEvent]:
        conversation = await self.get(owner_id, conversation_id)
        user_message = await self._repository.add_message(
            owner_id, conversation_id, role="user", status="complete", content=content
        )
        if user_message is None:
            raise ConversationNotFoundError
        if conversation.title == "New conversation":
            conversation.title = _title_from_content(content)
        draft = await self._repository.add_message(
            owner_id, conversation_id, role="assistant", status="streaming", content=""
        )
        if draft is None:
            raise ConversationNotFoundError
        await self._repository.commit()
        draft_stream = self._stream_draft(
            owner_id,
            conversation,
            draft,
            {"messages": [HumanMessage(content=content)]},
            execution_kind="chat",
        )
        try:
            async for event in draft_stream:
                yield event
        finally:
            await draft_stream.aclose()

    async def stream_resume(
        self, owner_id: UUID, conversation_id: UUID
    ) -> AsyncIterator[ChatStreamEvent]:
        conversation = await self.get(owner_id, conversation_id)
        if (
            not conversation.messages
            or conversation.messages[-1].status != "interrupted"
        ):
            raise ConversationNotFoundError
        draft = await self._repository.add_message(
            owner_id, conversation_id, role="assistant", status="streaming", content=""
        )
        if draft is None:
            raise ConversationNotFoundError
        await self._repository.commit()
        draft_stream = self._stream_draft(
            owner_id, conversation, draft, None, execution_kind="resume"
        )
        try:
            async for event in draft_stream:
                yield event
        finally:
            await draft_stream.aclose()

    async def _stream_draft(
        self,
        owner_id: UUID,
        conversation: Conversation,
        draft: Message,
        input_value: object | None,
        *,
        execution_kind: str,
    ) -> AsyncGenerator[ChatStreamEvent]:
        text = ""
        last_flush_length = 0
        loop = asyncio.get_running_loop()
        started_at = loop.time()
        last_flush_time = loop.time()
        completed = False
        token_count = 0
        event_count = 0
        outcome = "interrupted"
        observation = self._observability.start_execution(
            owner_id=owner_id,
            conversation_id=conversation.id,
            thread_id=conversation.thread_id,
            execution_kind=execution_kind,
        )
        try:
            graph = self._graph_factory(self._saver)
            async for item in graph.astream(
                input_value,
                config={
                    **thread_config(conversation.thread_id),
                    "recursion_limit": GRAPH_RECURSION_LIMIT,
                    "callbacks": observation.callbacks,
                },
                stream_mode="messages",
            ):
                token = _extract_ai_text(item)
                if token is None:
                    continue
                text += token
                token_count += 1
                event_count += 1
                if (
                    len(text) - last_flush_length >= STREAM_FLUSH_CHARACTERS
                    or loop.time() - last_flush_time >= STREAM_FLUSH_SECONDS
                ):
                    await self._repository.update_message(
                        draft, content=text, status="streaming"
                    )
                    await self._repository.commit()
                    last_flush_length, last_flush_time = len(text), loop.time()
                yield ChatStreamEvent(SseEventType.TOKEN, TokenEventPayload(text=token))
        except asyncio.CancelledError:
            outcome = "interrupted"
            await self._repository.update_message(
                draft, content=text, status="interrupted"
            )
            await self._repository.commit()
            raise
        except ProviderConfigurationError:
            outcome = "provider_configuration_error"
            logger.exception(
                "conversation_stream_provider_configuration_failed correlation_id=%s",
                observation.correlation_id,
            )
            await self._repository.update_message(
                draft, content=text, status="interrupted"
            )
            await self._repository.commit()
            yield ChatStreamEvent(
                SseEventType.ERROR,
                ErrorEventPayload(
                    code=PROVIDER_CONFIGURATION_ERROR_CODE,
                    message=PROVIDER_CONFIGURATION_ERROR_MESSAGE,
                ),
            )
            return
        except Exception:
            outcome = "failed"
            logger.exception(
                "conversation_stream_failed correlation_id=%s",
                observation.correlation_id,
            )
            await self._repository.update_message(
                draft, content=text, status="interrupted"
            )
            await self._repository.commit()
            yield ChatStreamEvent(
                SseEventType.ERROR,
                ErrorEventPayload(
                    code=CHAT_STREAM_ERROR_CODE, message=CHAT_STREAM_ERROR_MESSAGE
                ),
            )
            return
        else:
            await self._repository.update_message(
                draft, content=text, status="complete"
            )
            await self._repository.commit()
            completed = True
            outcome = "completed"
            event_count += 1
            yield ChatStreamEvent(SseEventType.DONE, DoneEventPayload())
        finally:
            # Disconnecting the SSE response closes this generator rather than
            # necessarily raising CancelledError into it. Persist that draft too.
            if not completed and draft.status == "streaming":
                await self._repository.update_message(
                    draft, content=text, status="interrupted"
                )
                await self._repository.commit()
            duration_ms = round((loop.time() - started_at) * 1000)
            observation.complete(
                outcome=outcome,
                duration_ms=duration_ms,
                token_count=token_count,
                event_count=event_count,
            )
            self._observability.flush()
            logger.info(
                "conversation_stream_finished correlation_id=%s execution_kind=%s "
                "outcome=%s duration_ms=%s token_count=%s event_count=%s",
                observation.correlation_id,
                execution_kind,
                outcome,
                duration_ms,
                token_count,
                event_count,
            )


def _title_from_content(content: str) -> str:
    return " ".join(content.split())[:60]
