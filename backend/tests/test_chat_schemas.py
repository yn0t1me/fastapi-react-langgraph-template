"""Tests for the public chat request and SSE payload contracts."""

from __future__ import annotations

import pytest
from app.schemas.chat import (
    MAX_CHAT_MESSAGE_CONTENT_LENGTH,
    MAX_CHAT_MESSAGES,
    ChatMessage,
    ChatRequest,
    ChatRole,
    DoneEventPayload,
    ErrorEventPayload,
    SseEventType,
    TokenEventPayload,
)
from pydantic import ValidationError


def test_chat_request_accepts_and_normalizes_a_multi_turn_history() -> None:
    request = ChatRequest(
        messages=[
            {"role": "user", "content": "  What is this template?  "},
            {"role": "assistant", "content": "A FastAPI starter."},
            {"role": "user", "content": "  Thanks. "},
        ]
    )

    assert request.messages == [
        ChatMessage(role=ChatRole.USER, content="What is this template?"),
        ChatMessage(role=ChatRole.ASSISTANT, content="A FastAPI starter."),
        ChatMessage(role=ChatRole.USER, content="Thanks."),
    ]


@pytest.mark.parametrize("role", ["system", "tool", "unknown"])
def test_chat_message_rejects_unsupported_roles(role: str) -> None:
    with pytest.raises(ValidationError):
        ChatMessage(role=role, content="Hello")


@pytest.mark.parametrize("content", ["", " \t\n "])
def test_chat_message_rejects_empty_content(content: str) -> None:
    with pytest.raises(ValidationError):
        ChatMessage(role=ChatRole.USER, content=content)


def test_chat_message_enforces_content_length_after_trimming() -> None:
    accepted_content = "a" * MAX_CHAT_MESSAGE_CONTENT_LENGTH
    assert (
        ChatMessage(role=ChatRole.USER, content=accepted_content).content
        == accepted_content
    )

    with pytest.raises(ValidationError):
        ChatMessage(
            role=ChatRole.USER,
            content=f"{'a' * MAX_CHAT_MESSAGE_CONTENT_LENGTH} extra",
        )


def test_chat_request_enforces_history_count_boundaries() -> None:
    accepted_messages = [
        ChatMessage(role=ChatRole.USER, content="Hello")
        for _ in range(MAX_CHAT_MESSAGES)
    ]
    assert len(ChatRequest(messages=accepted_messages).messages) == MAX_CHAT_MESSAGES

    with pytest.raises(ValidationError):
        ChatRequest(messages=[])

    with pytest.raises(ValidationError):
        ChatRequest(messages=accepted_messages + [accepted_messages[0]])


def test_chat_request_requires_the_latest_message_to_be_from_the_user() -> None:
    with pytest.raises(ValidationError):
        ChatRequest(
            messages=[
                ChatMessage(role=ChatRole.USER, content="Hello"),
                ChatMessage(role=ChatRole.ASSISTANT, content="Hi"),
            ]
        )


def test_sse_payload_contracts_validate_expected_data() -> None:
    assert TokenEventPayload(text="partial response").model_dump() == {
        "text": "partial response"
    }
    assert ErrorEventPayload(
        code="provider_unavailable", message="Try again."
    ).model_dump() == {
        "code": "provider_unavailable",
        "message": "Try again.",
    }
    assert DoneEventPayload().model_dump() == {}
    assert SseEventType.TOKEN.value == "token"


@pytest.mark.parametrize("payload", [{"text": ""}, {}])
def test_token_event_payload_requires_non_empty_text(payload: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        TokenEventPayload.model_validate(payload)


def test_done_event_payload_rejects_unexpected_data() -> None:
    with pytest.raises(ValidationError):
        DoneEventPayload(extra="not allowed")
