"""Typed, local configuration for the backend application."""

from __future__ import annotations

from pathlib import Path

from pydantic import HttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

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

    @field_validator(
        "openai_api_key",
        "openai_base_url",
        "postgres_url",
        "checkpoint_postgres_url",
        "app_log_file",
        mode="before",
    )
    @classmethod
    def empty_optional_values_are_none(cls, value: object) -> object:
        """Treat blank entries in the checked-in environment template as unset."""

        if isinstance(value, str) and not value.strip():
            return None
        return value


def get_settings() -> Settings:
    """Create application settings without exposing secret values in logs."""

    return Settings()
