"""Public conversation, owner-isolation, and single-turn chat contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.chat import MAX_CHAT_MESSAGE_CONTENT_LENGTH


class ConversationCreateRequest(BaseModel):
    """An intentionally empty request for a new owner-scoped conversation."""


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationMessageResponse(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    status: Literal["complete", "streaming", "interrupted"]
    content: str
    created_at: datetime


class ConversationDetailResponse(ConversationResponse):
    messages: list[ConversationMessageResponse]


class ConversationChatRequest(BaseModel):
    """One new user input; durable graph state supplies earlier context."""

    content: str = Field(max_length=MAX_CHAT_MESSAGE_CONTENT_LENGTH)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            msg = "Message content must not be empty."
            raise ValueError(msg)
        return value
