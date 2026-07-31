"""Tests for the explicit LangGraph checkpoint bootstrap boundary."""

from __future__ import annotations

import pytest
from app.config import Settings
from app.db.checkpoint_setup import (
    CheckpointerConfigurationError,
    setup_checkpointer,
)


async def test_setup_checkpointer_requires_a_configured_url() -> None:
    with pytest.raises(CheckpointerConfigurationError):
        await setup_checkpointer(Settings(_env_file=None))
