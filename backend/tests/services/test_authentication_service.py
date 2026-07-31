"""Database-free refresh rotation and replay-family lifecycle tests."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from app.db.models import RefreshSession, User
from app.services.authentication_service import (
    AuthenticationError,
    AuthenticationService,
)


class FakeAuthenticationRepository:
    def __init__(self) -> None:
        self.users: dict[UUID, User] = {}
        self.by_email: dict[str, User] = {}
        self.sessions: list[RefreshSession] = []
        self.commits = 0

    async def create_user(self, *, email: str, password_hash: str) -> User:
        user = User(id=uuid4(), email=email, password_hash=password_hash)
        self.users[user.id] = user
        self.by_email[email] = user
        return user

    async def get_user_by_email(self, email: str) -> User | None:
        return self.by_email.get(email)

    async def get_user(self, user_id: UUID) -> User | None:
        return self.users.get(user_id)

    async def create_refresh_session(self, **values: object) -> RefreshSession:
        session = RefreshSession(id=uuid4(), **values)
        now = datetime.now(UTC)
        session.created_at = now
        session.last_used_at = now
        self.sessions.append(session)
        return session

    async def get_refresh_session_by_digest(
        self, digest: str, *, for_update: bool = False
    ) -> RefreshSession | None:
        del for_update
        return next(
            (item for item in self.sessions if item.token_digest == digest), None
        )

    async def list_refresh_sessions(self, user_id: UUID) -> list[RefreshSession]:
        return [item for item in self.sessions if item.user_id == user_id]

    async def get_refresh_sessions_in_family(
        self, user_id: UUID, family_id: UUID
    ) -> list[RefreshSession]:
        return [
            item
            for item in self.sessions
            if item.user_id == user_id and item.family_id == family_id
        ]

    async def revoke_family(
        self, user_id: UUID, family_id: UUID, *, reason: str, now: datetime
    ) -> None:
        for item in await self.get_refresh_sessions_in_family(user_id, family_id):
            if item.revoked_at is None:
                item.revoked_at, item.revocation_reason = now, reason

    async def commit(self) -> None:
        self.commits += 1


async def test_refresh_rotation_preserves_family_and_absolute_expiry() -> None:
    repository = FakeAuthenticationRepository()
    service = AuthenticationService(repository)  # type: ignore[arg-type]
    login = await service.register(
        email="person@example.test",
        password="long-enough-password",
        user_agent=" agent ",
    )

    replacement = await service.refresh(login.token, user_agent="new agent")

    assert replacement.user.id == login.user.id
    assert replacement.refresh_session.family_id == login.refresh_session.family_id
    assert replacement.refresh_session.parent_id == login.refresh_session.id
    assert (
        replacement.refresh_session.absolute_expires_at
        == login.refresh_session.absolute_expires_at
    )
    assert login.refresh_session.rotated_at is not None
    assert replacement.refresh_session.user_agent == "new agent"


async def test_replayed_rotated_refresh_revokes_its_entire_family() -> None:
    repository = FakeAuthenticationRepository()
    service = AuthenticationService(repository)  # type: ignore[arg-type]
    login = await service.register(
        email="person@example.test", password="long-enough-password", user_agent=None
    )
    replacement = await service.refresh(login.token, user_agent=None)

    with pytest.raises(AuthenticationError):
        await service.refresh(login.token, user_agent=None)

    family = await repository.get_refresh_sessions_in_family(
        login.user.id, login.refresh_session.family_id
    )
    assert {item.revocation_reason for item in family} == {"replay_or_expired"}
    with pytest.raises(AuthenticationError):
        await service.refresh(replacement.token, user_agent=None)


async def test_revoke_other_session_is_owner_scoped() -> None:
    repository = FakeAuthenticationRepository()
    service = AuthenticationService(repository)  # type: ignore[arg-type]
    first = await service.register(
        email="person@example.test", password="long-enough-password", user_agent=None
    )
    other = await service.login(
        email="person@example.test", password="long-enough-password", user_agent=None
    )

    await service.revoke_other_session(
        first.user.id, first.refresh_session.family_id, other.refresh_session.family_id
    )

    assert other.refresh_session.revoked_at is not None
    assert first.refresh_session.revoked_at is None
