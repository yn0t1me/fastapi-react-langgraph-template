"""Account authentication and rotating refresh-session lifecycle."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from app.core.auth import (
    generate_refresh_token,
    hash_password,
    normalize_email,
    token_digest,
    validate_password,
    verify_password,
)
from app.db.models import RefreshSession, User
from app.db.repositories import AuthenticationRepository, DuplicateEmailError

REFRESH_IDLE_LIFETIME = timedelta(days=14)
REFRESH_ABSOLUTE_LIFETIME = timedelta(days=30)


class AuthenticationError(LookupError):
    """A deliberately generic credential or refresh failure."""


class DuplicateAccountError(AuthenticationError):
    """The normalized email address is already registered."""


class SessionNotFoundError(LookupError):
    """A device session is absent, foreign, or not revocable by this request."""


class AuthenticatedSession:
    """The safe user plus opaque refresh secret returned only to the route layer."""

    def __init__(self, user: User, refresh_session: RefreshSession, token: str) -> None:
        self.user = user
        self.refresh_session = refresh_session
        self.token = token


class AuthenticationService:
    """Coordinates password verification and server-owned refresh rows."""

    def __init__(self, repository: AuthenticationRepository) -> None:
        self._repository = repository

    async def register(
        self, *, email: str, password: str, user_agent: str | None
    ) -> AuthenticatedSession:
        normalized_email = normalize_email(email)
        validate_password(password)
        if await self._repository.get_user_by_email(normalized_email) is not None:
            raise DuplicateAccountError
        try:
            user = await self._repository.create_user(
                email=normalized_email, password_hash=hash_password(password)
            )
        except DuplicateEmailError as exception:
            raise DuplicateAccountError from exception
        return await self._create_login_session(user, user_agent=user_agent)

    async def login(
        self, *, email: str, password: str, user_agent: str | None
    ) -> AuthenticatedSession:
        user = await self._repository.get_user_by_email(normalize_email(email))
        if user is None or not verify_password(user.password_hash, password):
            raise AuthenticationError
        return await self._create_login_session(user, user_agent=user_agent)

    async def refresh(
        self, refresh_token: str, *, user_agent: str | None
    ) -> AuthenticatedSession:
        now = datetime.now(UTC)
        session = await self._repository.get_refresh_session_by_digest(
            token_digest(refresh_token), for_update=True
        )
        if session is None:
            raise AuthenticationError
        if _is_refreshable(session, now):
            session.rotated_at = now
            session.last_used_at = now
            token = generate_refresh_token()
            replacement = await self._repository.create_refresh_session(
                user_id=session.user_id,
                family_id=session.family_id,
                token_digest=token_digest(token),
                parent_id=session.id,
                user_agent=_safe_user_agent(user_agent) or session.user_agent,
                idle_expires_at=min(
                    now + REFRESH_IDLE_LIFETIME, session.absolute_expires_at
                ),
                absolute_expires_at=session.absolute_expires_at,
            )
            user = await self._repository.get_user(session.user_id)
            if user is None:
                raise AuthenticationError
            await self._repository.commit()
            return AuthenticatedSession(user, replacement, token)
        await self._repository.revoke_family(
            session.user_id, session.family_id, reason="replay_or_expired", now=now
        )
        await self._repository.commit()
        raise AuthenticationError

    async def logout(self, user_id: UUID, family_id: UUID) -> None:
        await self._repository.revoke_family(
            user_id, family_id, reason="logout", now=datetime.now(UTC)
        )
        await self._repository.commit()

    async def get_user(self, user_id: UUID) -> User | None:
        """Load a user for a previously verified access-token subject."""

        return await self._repository.get_user(user_id)

    async def list_sessions(
        self, user_id: UUID, current_family_id: UUID
    ) -> list[RefreshSession]:
        now = datetime.now(UTC)
        active: dict[UUID, RefreshSession] = {}
        for session in await self._repository.list_refresh_sessions(user_id):
            if _is_active(session, now):
                current = active.get(session.family_id)
                if current is None or session.last_used_at > current.last_used_at:
                    active[session.family_id] = session
        return list(active.values())

    async def revoke_other_session(
        self, user_id: UUID, current_family_id: UUID, family_id: UUID
    ) -> None:
        if family_id == current_family_id:
            raise SessionNotFoundError
        sessions = await self._repository.get_refresh_sessions_in_family(
            user_id, family_id
        )
        if not sessions:
            raise SessionNotFoundError
        await self._repository.revoke_family(
            user_id, family_id, reason="device_revoked", now=datetime.now(UTC)
        )
        await self._repository.commit()

    async def revoke_other_sessions(
        self, user_id: UUID, current_family_id: UUID
    ) -> None:
        now = datetime.now(UTC)
        families = {
            session.family_id
            for session in await self._repository.list_refresh_sessions(user_id)
            if session.family_id != current_family_id and _is_active(session, now)
        }
        for family_id in families:
            await self._repository.revoke_family(
                user_id, family_id, reason="other_devices", now=now
            )
        await self._repository.commit()

    async def _create_login_session(
        self, user: User, *, user_agent: str | None
    ) -> AuthenticatedSession:
        now = datetime.now(UTC)
        token = generate_refresh_token()
        session = await self._repository.create_refresh_session(
            user_id=user.id,
            family_id=uuid4(),
            token_digest=token_digest(token),
            parent_id=None,
            user_agent=_safe_user_agent(user_agent),
            idle_expires_at=now + REFRESH_IDLE_LIFETIME,
            absolute_expires_at=now + REFRESH_ABSOLUTE_LIFETIME,
        )
        await self._repository.commit()
        return AuthenticatedSession(user, session, token)


def _is_active(session: RefreshSession, now: datetime) -> bool:
    return (
        session.revoked_at is None
        and now < session.idle_expires_at
        and now < session.absolute_expires_at
    )


def _is_refreshable(session: RefreshSession, now: datetime) -> bool:
    return _is_active(session, now) and session.rotated_at is None


def _safe_user_agent(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = " ".join(value.split())
    return normalized[:512] or None
