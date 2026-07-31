"""The injectable LangGraph agent loop used by the streaming chat service."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, cast

from langchain_core.messages import BaseMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.config import Settings, get_settings
from app.tools.template_info import get_template_info


class ProviderConfigurationError(ValueError):
    """Raised when an agent is requested without usable provider settings."""


class ToolBindableChatModel(Protocol):
    """The small model surface needed to construct the example graph."""

    def bind_tools(
        self, tools: Sequence[BaseTool], **kwargs: object
    ) -> Runnable[object, BaseMessage]: ...


TOOLS: tuple[BaseTool, ...] = (get_template_info,)


def create_chat_model(settings: Settings | None = None) -> ChatOpenAI:
    """Create the configured provider client only when a graph is being requested."""

    active_settings = settings or get_settings()
    if active_settings.openai_api_key is None:
        msg = (
            "TEMPLATE_OPENAI_API_KEY must be configured before creating the chat graph."
        )
        raise ProviderConfigurationError(msg)

    if active_settings.openai_base_url is not None:
        return ChatOpenAI(
            api_key=active_settings.openai_api_key,
            base_url=str(active_settings.openai_base_url),
            model=active_settings.openai_model,
        )
    return ChatOpenAI(
        api_key=active_settings.openai_api_key,
        model=active_settings.openai_model,
    )


def build_chat_graph(
    model: ToolBindableChatModel,
    *,
    checkpointer: BaseCheckpointSaver[str] | None = None,
) -> Runnable[object, object]:
    """Build ``model -> tools? -> model -> END`` around an injected model.

    Callers can supply a fake model in tests. Production code obtains a configured
    model through :func:`create_chat_model`, keeping provider validation out of
    imports and FastAPI application startup.
    """

    bound_model = model.bind_tools(TOOLS)

    def call_model(state: MessagesState) -> dict[str, list[BaseMessage]]:
        response = bound_model.invoke(state["messages"])
        return {"messages": [response]}

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", tools_condition, {"tools": "tools", END: END})
    graph.add_edge("tools", "model")
    return cast(Runnable[object, object], graph.compile(checkpointer=checkpointer))
