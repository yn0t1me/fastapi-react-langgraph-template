"""Owner-scoped persistence contracts and SQLAlchemy implementations."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Protocol, cast
from uuid import UUID

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Conversation, Message


class ConversationRepository(Protocol):
    """Persistence boundary that never resolves a conversation without an owner."""

    async def create_conversation(self, owner_id: str) -> Conversation: ...

    async def list_conversations(self, owner_id: str) -> Sequence[Conversation]: ...

    async def get_conversation(
        self, owner_id: str, conversation_id: UUID
    ) -> Conversation | None: ...

    async def delete_conversation(
        self, owner_id: str, conversation_id: UUID
    ) -> bool: ...

    async def add_message(
        self,
        owner_id: str,
        conversation_id: UUID,
        *,
        role: str,
        status: str,
        content: str,
    ) -> Message | None: ...

    async def update_message(
        self, message: Message, *, content: str, status: str
    ) -> None: ...

    async def commit(self) -> None: ...


class SqlAlchemyConversationRepository:
    """SQLAlchemy implementation of the owner-scoped conversation boundary."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_conversation(self, owner_id: str) -> Conversation:
        conversation = Conversation(owner_id=owner_id)
        self._session.add(conversation)
        await self._session.flush()
        return conversation

    async def list_conversations(self, owner_id: str) -> Sequence[Conversation]:
        result = await self._session.scalars(
            select(Conversation)
            .where(Conversation.owner_id == owner_id)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        )
        return result.all()

    async def get_conversation(
        self, owner_id: str, conversation_id: UUID
    ) -> Conversation | None:
        statement = (
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(
                Conversation.owner_id == owner_id,
                Conversation.id == conversation_id,
            )
        )
        result = await self._session.scalars(statement)
        return result.one_or_none()

    async def delete_conversation(self, owner_id: str, conversation_id: UUID) -> bool:
        result = await self._session.execute(
            delete(Conversation).where(
                Conversation.owner_id == owner_id,
                Conversation.id == conversation_id,
            )
        )
        cursor_result = cast(CursorResult[object], result)
        return cursor_result.rowcount == 1

    async def add_message(
        self,
        owner_id: str,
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
            conversation_id=conversation.id,
            role=role,
            status=status,
            content=content,
        )
        self._session.add(message)
        conversation.updated_at = datetime.now(UTC)
        await self._session.flush()
        return message

    async def update_message(
        self, message: Message, *, content: str, status: str
    ) -> None:
        message.content = content
        message.status = status
        message.conversation.updated_at = datetime.now(UTC)
        await self._session.flush()

    async def commit(self) -> None:
        await self._session.commit()
