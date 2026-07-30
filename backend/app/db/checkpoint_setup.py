"""Explicit bootstrap command for LangGraph's PostgreSQL checkpoint tables."""

from __future__ import annotations

import asyncio

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.config import Settings, get_settings


class CheckpointerConfigurationError(ValueError):
    """Raised when explicit checkpoint bootstrap lacks a connection URL."""


async def setup_checkpointer(settings: Settings | None = None) -> None:
    """Create or upgrade LangGraph-owned tables without touching app schemas.

    This function is intentionally only called by the explicit module command;
    FastAPI startup must never modify persistent schemas.
    """

    active_settings = settings or get_settings()
    if active_settings.checkpoint_postgres_url is None:
        msg = "TEMPLATE_CHECKPOINT_POSTGRES_URL must be configured."
        raise CheckpointerConfigurationError(msg)

    connection_url = active_settings.checkpoint_postgres_url.get_secret_value()
    async with AsyncPostgresSaver.from_conn_string(connection_url) as saver:
        await saver.setup()


def main() -> None:
    """Run the explicit LangGraph checkpointer bootstrap command."""

    asyncio.run(setup_checkpointer())


if __name__ == "__main__":
    main()
