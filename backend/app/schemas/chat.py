"""Public request and event contracts for the streaming chat API."""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.errors import ErrorResponse

MAX_CHAT_MESSAGES: Final = 50
MAX_CHAT_MESSAGE_CONTENT_LENGTH: Final = 8_000


class ChatRole(StrEnum):
    """Roles accepted from the browser's in-memory conversation history."""

    USER = "user"
    ASSISTANT = "assistant"


class ChatMessage(BaseModel):
    """One validated, client-supplied turn in the current conversation."""

    role: ChatRole
    content: str

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        """Normalize whitespace before applying public content limits."""

        normalized_value = value.strip()
        if not normalized_value:
            msg = "Message content must not be empty."
            raise ValueError(msg)
        if len(normalized_value) > MAX_CHAT_MESSAGE_CONTENT_LENGTH:
            msg = (
                "Message content must not exceed "
                f"{MAX_CHAT_MESSAGE_CONTENT_LENGTH} characters."
            )
            raise ValueError(msg)
        return normalized_value


class ChatRequest(BaseModel):
    """A browser-memory history ending with the new user message."""

    messages: list[ChatMessage] = Field(
        min_length=1,
        max_length=MAX_CHAT_MESSAGES,
    )

    @model_validator(mode="after")
    def validate_latest_message_role(self) -> ChatRequest:
        """Require a user turn so a request always asks the agent to respond."""

        if self.messages[-1].role is not ChatRole.USER:
            msg = "The latest message must have the user role."
            raise ValueError(msg)
        return self


class SseEventType(StrEnum):
    """Event names emitted by the chat stream."""

    TOKEN = "token"
    ERROR = "error"
    DONE = "done"


class TokenEventPayload(BaseModel):
    """A text increment to append to the pending assistant message."""

    text: str = Field(min_length=1)


class ErrorEventPayload(ErrorResponse):
    """Client-safe failure payload emitted after stream headers are committed."""


class DoneEventPayload(BaseModel):
    """Explicit empty payload marking successful stream completion."""

    model_config = ConfigDict(extra="forbid")
