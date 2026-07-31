"""Safe HTTP schemas for local account and device-session endpoints."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CredentialsRequest(BaseModel):
    """Email/password input accepted only by registration and login endpoints."""

    email: str = Field(max_length=254)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def require_email_shape(cls, value: str) -> str:
        normalized = value.strip()
        local, separator, domain = normalized.partition("@")
        if not separator or not local or not domain or "." not in domain:
            msg = "Email address is invalid."
            raise ValueError(msg)
        return normalized


class AuthenticatedUserResponse(BaseModel):
    """Identity data safe to expose to an authenticated browser."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str


class DeviceSessionResponse(BaseModel):
    """A safe, family-level device session representation."""

    family_id: UUID
    user_agent: str | None
    created_at: datetime
    last_used_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    is_current: bool
