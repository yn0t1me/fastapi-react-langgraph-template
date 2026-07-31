"""Real PostgreSQL coverage for refresh-token rotation and replay revocation."""

from __future__ import annotations

from uuid import uuid4

import pytest
from app.config import Settings
from app.db.models import User
from app.db.repositories import SqlAlchemyAuthenticationRepository
from app.db.session import create_database_engine, create_session_factory
from app.services.authentication_service import (
    AuthenticationError,
    AuthenticationService,
)
from sqlalchemy import delete

POSTGRES_URL = (
    "postgresql+asyncpg://fastapi_langgraph:fastapi_langgraph@127.0.0.1:5432/"
    "fastapi_langgraph"
)


@pytest.mark.integration
async def test_postgres_refresh_replay_revokes_every_family_token() -> None:
    """A consumed token cannot race/replay without invalidating its successor."""

    engine = create_database_engine(Settings(_env_file=None, postgres_url=POSTGRES_URL))
    session_factory = create_session_factory(engine)
    email = f"refresh-{uuid4()}@example.test"
    try:
        async with session_factory() as session:
            service = AuthenticationService(SqlAlchemyAuthenticationRepository(session))
            login = await service.register(
                email=email, password="long-enough-password", user_agent=None
            )
            replacement = await service.refresh(login.token, user_agent=None)

            with pytest.raises(AuthenticationError):
                await service.refresh(login.token, user_agent=None)
            with pytest.raises(AuthenticationError):
                await service.refresh(replacement.token, user_agent=None)

            await session.execute(delete(User).where(User.id == login.user.id))
            await session.commit()
    finally:
        await engine.dispose()
