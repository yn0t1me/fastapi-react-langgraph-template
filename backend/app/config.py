"""Typed, local configuration for the backend application."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import HttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIRECTORY = Path(__file__).resolve().parent.parent
ENVIRONMENT_FILE = BACKEND_DIRECTORY / ".env"


class Settings(BaseSettings):
    """Settings loaded from project-prefixed environment sources."""

    model_config = SettingsConfigDict(
        env_file=ENVIRONMENT_FILE,
        env_file_encoding="utf-8",
        env_prefix="TEMPLATE_",
        extra="ignore",
    )

    openai_api_key: SecretStr | None = None
    openai_base_url: HttpUrl | None = None
    openai_model: str = "gpt-4.1-mini"
    postgres_url: SecretStr | None = None
    checkpoint_postgres_url: SecretStr | None = None
    app_log_level: str = "INFO"
    app_log_file: Path | None = None
    app_log_message_previews: bool = False
    app_environment: Literal["development", "production"] = "development"
    langfuse_enabled: bool = False
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_host: HttpUrl | None = None
    langfuse_capture_content: bool = False
    observability_hmac_secret: SecretStr | None = None
    auth_jwt_secret: SecretStr | None = None
    auth_cookie_secure: bool = False
    auth_trusted_origins: Annotated[tuple[str, ...], NoDecode] = ()

    @field_validator(
        "openai_api_key",
        "openai_base_url",
        "postgres_url",
        "checkpoint_postgres_url",
        "app_log_file",
        "langfuse_public_key",
        "langfuse_secret_key",
        "langfuse_host",
        "observability_hmac_secret",
        "auth_jwt_secret",
        mode="before",
    )
    @classmethod
    def empty_optional_values_are_none(cls, value: object) -> object:
        """Treat blank entries in the checked-in environment template as unset."""

        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def langfuse_capture_content_enabled(self) -> bool:
        """Allow trace content only through an explicit development opt-in."""

        return (
            self.langfuse_enabled
            and self.langfuse_capture_content
            and self.app_environment == "development"
        )

    @field_validator("auth_trusted_origins", mode="before")
    @classmethod
    def split_auth_trusted_origins(cls, value: object) -> object:
        """Accept a readable comma-separated origin allowlist in ``.env``."""

        if isinstance(value, str):
            return tuple(
                origin.strip() for origin in value.split(",") if origin.strip()
            )
        return value


def get_settings() -> Settings:
    """Create application settings without exposing secret values in logs."""

    return Settings()
