"""Explicit bootstrap command for LangGraph's PostgreSQL checkpoint tables."""

from __future__ import annotations

import asyncio

from app.config import Settings
from app.db.checkpointer import (
    CheckpointerConfigurationError as _CheckpointerConfigurationError,
)
from app.db.checkpointer import open_checkpointer

CheckpointerConfigurationError = _CheckpointerConfigurationError


async def setup_checkpointer(settings: Settings | None = None) -> None:
    """Create or upgrade LangGraph-owned tables without touching app schemas.

    This function is intentionally only called by the explicit module command;
    FastAPI startup must never modify persistent schemas.
    """

    async with open_checkpointer(settings) as saver:
        await saver.setup()


def main() -> None:
    """Run the explicit LangGraph checkpointer bootstrap command."""

    asyncio.run(setup_checkpointer())


if __name__ == "__main__":
    main()
