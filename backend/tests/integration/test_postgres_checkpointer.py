"""Real PostgreSQL checks for durable graph state across saver instances."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import uuid4

import pytest
from app.config import Settings
from app.db.checkpoint_setup import setup_checkpointer
from app.db.checkpointer import (
    delete_checkpoint_thread,
    open_checkpointer,
    thread_config,
)
from app.graphs.chat_agent import build_chat_graph
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import RunnableLambda
from langchain_core.tools import BaseTool

POSTGRES_URL = (
    "postgresql://fastapi_langgraph:fastapi_langgraph@127.0.0.1:5432/fastapi_langgraph"
)


class DeterministicModel:
    """A no-I/O model that makes checkpoint verification independent of providers."""

    def bind_tools(
        self, tools: Sequence[BaseTool], **kwargs: object
    ) -> RunnableLambda[list[BaseMessage], BaseMessage]:
        del tools, kwargs
        return RunnableLambda(lambda _messages: AIMessage(content="persisted answer"))


def settings() -> Settings:
    return Settings(_env_file=None, checkpoint_postgres_url=POSTGRES_URL)


@pytest.mark.integration
async def test_checkpoint_survives_a_new_saver_and_deletes_by_thread() -> None:
    await setup_checkpointer(settings())
    thread_id = uuid4()
    config = thread_config(thread_id)

    async with open_checkpointer(settings()) as first_saver:
        first_graph = build_chat_graph(DeterministicModel(), checkpointer=first_saver)
        result = await first_graph.ainvoke(
            {"messages": [HumanMessage(content="remember this")]}, config=config
        )
        assert result["messages"][-1].content == "persisted answer"

    async with open_checkpointer(settings()) as second_saver:
        checkpoint = await second_saver.aget_tuple(config)
        assert checkpoint is not None
        assert (
            checkpoint.checkpoint["channel_values"]["messages"][-1].content
            == "persisted answer"
        )
        await delete_checkpoint_thread(second_saver, thread_id)

    async with open_checkpointer(settings()) as third_saver:
        assert await third_saver.aget_tuple(config) is None
