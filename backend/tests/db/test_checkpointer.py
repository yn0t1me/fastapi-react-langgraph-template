"""Unit tests for explicit durable-checkpoint lifecycle helpers."""

from __future__ import annotations

from uuid import uuid4

import pytest
from app.config import Settings
from app.db.checkpointer import (
    CheckpointerConfigurationError,
    open_checkpointer,
    thread_config,
)


async def test_open_checkpointer_requires_a_project_prefixed_url() -> None:
    with pytest.raises(CheckpointerConfigurationError, match="TEMPLATE_CHECKPOINT"):
        async with open_checkpointer(Settings(_env_file=None)):
            pass


def test_thread_config_only_accepts_the_server_owned_thread_identifier() -> None:
    thread_id = uuid4()

    assert thread_config(thread_id) == {"configurable": {"thread_id": str(thread_id)}}
