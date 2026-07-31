"""Owner-scoped persistence contracts and SQLAlchemy implementations."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Protocol, cast
from uuid import UUID

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Conversation, Message, RefreshSession, User


class DuplicateEmailError(ValueError):
    """A database uniqueness race detected while creating a local account."""


class ConversationRepository(Protocol):
    """Persistence boundary that never resolves a conversation without an owner."""

    async def create_conversation(self, owner_id: UUID) -> Conversation: ...

    async def list_conversations(self, owner_id: UUID) -> Sequence[Conversation]: ...

    async def get_conversation(
        self, owner_id: UUID, conversation_id: UUID
    ) -> Conversation | None: ...

    async def delete_conversation(
        self, owner_id: UUID, conversation_id: UUID
    ) -> bool: ...

    async def add_message(
        self,
        owner_id: UUID,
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

    async def create_conversation(self, owner_id: UUID) -> Conversation:
        conversation = Conversation(owner_id=owner_id)
        self._session.add(conversation)
        await self._session.flush()
        return conversation

    async def list_conversations(self, owner_id: UUID) -> Sequence[Conversation]:
        result = await self._session.scalars(
            select(Conversation)
            .where(Conversation.owner_id == owner_id)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        )
        return result.all()

    async def get_conversation(
        self, owner_id: UUID, conversation_id: UUID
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

    async def delete_conversation(self, owner_id: UUID, conversation_id: UUID) -> bool:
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


class AuthenticationRepository(Protocol):
    """Persistence boundary for local accounts and rotating refresh credentials."""

    async def create_user(self, *, email: str, password_hash: str) -> User: ...

    async def get_user_by_email(self, email: str) -> User | None: ...

    async def get_user(self, user_id: UUID) -> User | None: ...

    async def create_refresh_session(
        self,
        *,
        user_id: UUID,
        family_id: UUID,
        token_digest: str,
        parent_id: UUID | None,
        user_agent: str | None,
        idle_expires_at: datetime,
        absolute_expires_at: datetime,
    ) -> RefreshSession: ...

    async def get_refresh_session_by_digest(
        self, token_digest: str, *, for_update: bool = False
    ) -> RefreshSession | None: ...

    async def list_refresh_sessions(
        self, user_id: UUID
    ) -> Sequence[RefreshSession]: ...

    async def get_refresh_sessions_in_family(
        self, user_id: UUID, family_id: UUID
    ) -> Sequence[RefreshSession]: ...

    async def revoke_family(
        self, user_id: UUID, family_id: UUID, *, reason: str, now: datetime
    ) -> None: ...

    async def commit(self) -> None: ...


class SqlAlchemyAuthenticationRepository:
    """SQLAlchemy implementation for authentication-owned tables.

    Session rotation and revocation remain service-level transactional operations;
    this repository exposes only user-scoped rows for that use case.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_user(self, *, email: str, password_hash: str) -> User:
        user = User(email=email, password_hash=password_hash)
        self._session.add(user)
        try:
            await self._session.flush()
        except IntegrityError as exception:
            await self._session.rollback()
            raise DuplicateEmailError from exception
        return user

    async def get_user_by_email(self, email: str) -> User | None:
        result = await self._session.scalars(select(User).where(User.email == email))
        return result.one_or_none()

    async def get_user(self, user_id: UUID) -> User | None:
        return await self._session.get(User, user_id)

    async def create_refresh_session(
        self,
        *,
        user_id: UUID,
        family_id: UUID,
        token_digest: str,
        parent_id: UUID | None,
        user_agent: str | None,
        idle_expires_at: datetime,
        absolute_expires_at: datetime,
    ) -> RefreshSession:
        refresh_session = RefreshSession(
            user_id=user_id,
            family_id=family_id,
            token_digest=token_digest,
            parent_id=parent_id,
            user_agent=user_agent,
            idle_expires_at=idle_expires_at,
            absolute_expires_at=absolute_expires_at,
        )
        self._session.add(refresh_session)
        await self._session.flush()
        return refresh_session

    async def get_refresh_session_by_digest(
        self, token_digest: str, *, for_update: bool = False
    ) -> RefreshSession | None:
        statement = select(RefreshSession).where(
            RefreshSession.token_digest == token_digest
        )
        if for_update:
            statement = statement.with_for_update()
        result = await self._session.scalars(statement)
        return result.one_or_none()

    async def list_refresh_sessions(self, user_id: UUID) -> Sequence[RefreshSession]:
        result = await self._session.scalars(
            select(RefreshSession)
            .where(RefreshSession.user_id == user_id)
            .order_by(RefreshSession.created_at.desc(), RefreshSession.id.desc())
        )
        return result.all()

    async def get_refresh_sessions_in_family(
        self, user_id: UUID, family_id: UUID
    ) -> Sequence[RefreshSession]:
        result = await self._session.scalars(
            select(RefreshSession).where(
                RefreshSession.user_id == user_id,
                RefreshSession.family_id == family_id,
            )
        )
        return result.all()

    async def revoke_family(
        self, user_id: UUID, family_id: UUID, *, reason: str, now: datetime
    ) -> None:
        sessions = await self.get_refresh_sessions_in_family(user_id, family_id)
        for refresh_session in sessions:
            if refresh_session.revoked_at is None:
                refresh_session.revoked_at = now
                refresh_session.revocation_reason = reason
        await self._session.flush()

    async def commit(self) -> None:
        await self._session.commit()
