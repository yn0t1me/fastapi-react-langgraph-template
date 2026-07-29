"""Tests for the provider-independent example agent graph."""

from __future__ import annotations

from collections.abc import Sequence

import pytest
from app.config import Settings
from app.graphs import chat_agent
from app.graphs.chat_agent import (
    ProviderConfigurationError,
    build_chat_graph,
    create_chat_model,
)
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableLambda
from langchain_core.tools import BaseTool


class FakeChatModel:
    """A scripted model that records binding and invocation without I/O."""

    def __init__(self, responses: list[AIMessage]) -> None:
        self.responses = iter(responses)
        self.bound_tools: tuple[BaseTool, ...] = ()
        self.invocations: list[list[BaseMessage]] = []

    def bind_tools(
        self, tools: Sequence[BaseTool], **kwargs: object
    ) -> RunnableLambda[list[BaseMessage], BaseMessage]:
        del kwargs
        self.bound_tools = tuple(tools)

        def respond(messages: list[BaseMessage]) -> BaseMessage:
            self.invocations.append(messages)
            return next(self.responses)

        return RunnableLambda(respond)


def test_graph_ends_after_a_model_response_without_tool_calls() -> None:
    """The conditional edge reaches END when the model makes no tool request."""

    model = FakeChatModel([AIMessage(content="A direct answer.")])
    graph = build_chat_graph(model)

    result = graph.invoke({"messages": [HumanMessage(content="Hello")]})

    assert model.bound_tools == (chat_agent.get_template_info,)
    assert len(model.invocations) == 1
    assert result["messages"][-1].content == "A direct answer."


def test_graph_routes_tool_call_then_returns_to_model() -> None:
    """A tool call executes only the approved tool before the next model turn."""

    model = FakeChatModel(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "get_template_info",
                        "args": {},
                        "id": "template-info-call",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="The template separates API, graphs, and tools."),
        ]
    )
    graph = build_chat_graph(model)

    result = graph.invoke({"messages": [HumanMessage(content="How is it structured?")]})

    assert len(model.invocations) == 2
    assert isinstance(model.invocations[1][-1], ToolMessage)
    assert "FastAPI" in model.invocations[1][-1].content
    assert (
        result["messages"][-1].content
        == "The template separates API, graphs, and tools."
    )


def test_model_creation_requires_an_api_key_without_constructing_a_client() -> None:
    """Provider validation happens at graph-use time rather than module import."""

    with pytest.raises(ProviderConfigurationError, match="TEMPLATE_OPENAI_API_KEY"):
        create_chat_model(Settings(_env_file=None, openai_api_key=None))


def test_model_creation_uses_injected_settings_without_a_provider_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The factory forwards model configuration while tests replace the client class."""

    captured_options: dict[str, object] = {}

    class FakeProviderClient:
        def __init__(self, **kwargs: object) -> None:
            captured_options.update(kwargs)

    monkeypatch.setattr(chat_agent, "ChatOpenAI", FakeProviderClient)
    settings = Settings(
        _env_file=None,
        openai_api_key="test-key",
        openai_base_url="https://compatible.example/v1",
        openai_model="compatible-model",
    )

    client = create_chat_model(settings)

    assert isinstance(client, FakeProviderClient)
    assert captured_options["api_key"].get_secret_value() == "test-key"
    assert captured_options["base_url"] == "https://compatible.example/v1"
    assert captured_options["model"] == "compatible-model"
