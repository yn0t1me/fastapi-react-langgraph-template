"""Explicit lifecycle helpers for LangGraph's PostgreSQL checkpoint saver."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.config import Settings, get_settings


class CheckpointerConfigurationError(ValueError):
    """Raised when checkpoint work is requested without its database URL."""


@asynccontextmanager
async def open_checkpointer(
    settings: Settings | None = None,
) -> AsyncIterator[AsyncPostgresSaver]:
    """Open one saver for an explicit operation without changing its schema.

    The caller owns this lifecycle. In particular, this function deliberately
    does not call ``setup()`` so FastAPI startup cannot mutate database schema.
    """

    active_settings = settings or get_settings()
    if active_settings.checkpoint_postgres_url is None:
        msg = "TEMPLATE_CHECKPOINT_POSTGRES_URL must be configured."
        raise CheckpointerConfigurationError(msg)

    url = active_settings.checkpoint_postgres_url.get_secret_value()
    async with AsyncPostgresSaver.from_conn_string(url) as saver:
        yield saver


def thread_config(thread_id: UUID) -> dict[str, dict[str, str]]:
    """Create graph configuration from a server-owned stable thread identifier."""

    return {"configurable": {"thread_id": str(thread_id)}}


async def delete_checkpoint_thread(saver: AsyncPostgresSaver, thread_id: UUID) -> None:
    """Permanently remove every checkpoint belonging to one conversation thread."""

    await saver.adelete_thread(str(thread_id))
