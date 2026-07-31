"""Lazy async SQLAlchemy engine and session construction."""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import Settings, get_settings


class DatabaseConfigurationError(ValueError):
    """Raised when a database operation is requested without an application URL."""


def create_database_engine(settings: Settings | None = None) -> AsyncEngine:
    """Create an engine only when persistence is explicitly needed."""

    active_settings = settings or get_settings()
    if active_settings.postgres_url is None:
        msg = "TEMPLATE_POSTGRES_URL must be configured."
        raise DatabaseConfigurationError(msg)

    return create_async_engine(
        active_settings.postgres_url.get_secret_value(), pool_pre_ping=True
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Build the session factory used by repositories and later request services."""

    return async_sessionmaker(engine, expire_on_commit=False)


async def session_scope(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """Yield a transactional session without coupling it to FastAPI dependencies."""

    async with session_factory() as session:
        yield session
