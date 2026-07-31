from __future__ import annotations

from pathlib import Path

import pytest
from app.config import Settings
from app.core.auth import AuthenticationConfigurationError
from app.main import create_app


def test_settings_use_safe_defaults_without_a_local_environment_file(
    monkeypatch,
) -> None:
    for name in (
        "TEMPLATE_OPENAI_API_KEY",
        "TEMPLATE_OPENAI_BASE_URL",
        "TEMPLATE_OPENAI_MODEL",
        "TEMPLATE_APP_LOG_LEVEL",
        "TEMPLATE_APP_LOG_FILE",
        "TEMPLATE_APP_LOG_MESSAGE_PREVIEWS",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(_env_file=None)

    assert settings.openai_api_key is None
    assert settings.openai_base_url is None
    assert settings.openai_model == "gpt-4.1-mini"
    assert settings.app_log_level == "INFO"
    assert settings.app_log_file is None
    assert settings.app_log_message_previews is False
    assert settings.app_environment == "development"
    assert settings.auth_jwt_secret is None
    assert settings.auth_cookie_secure is False
    assert settings.auth_trusted_origins == ()


def test_settings_treat_blank_optional_environment_values_as_unset(
    monkeypatch,
) -> None:
    monkeypatch.setenv("TEMPLATE_OPENAI_API_KEY", "")
    monkeypatch.setenv("TEMPLATE_OPENAI_BASE_URL", "")
    monkeypatch.setenv("TEMPLATE_APP_LOG_FILE", "")

    settings = Settings(_env_file=None)

    assert settings.openai_api_key is None
    assert settings.openai_base_url is None
    assert settings.app_log_file is None


def test_settings_read_values_from_an_environment_file(tmp_path: Path) -> None:
    environment_file = tmp_path / ".env"
    environment_file.write_text(
        "TEMPLATE_OPENAI_MODEL=local-compatible-model\n"
        "TEMPLATE_APP_LOG_LEVEL=WARNING\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=environment_file)

    assert settings.openai_model == "local-compatible-model"
    assert settings.app_log_level == "WARNING"


def test_project_prefix_ignores_inherited_openai_environment(
    monkeypatch, tmp_path: Path
) -> None:
    """Project settings must not read a developer's generic OpenAI variables."""

    monkeypatch.setenv("OPENAI_API_KEY", "global-key")
    monkeypatch.setenv("OPENAI_MODEL", "global-model")
    environment_file = tmp_path / ".env"
    environment_file.write_text(
        "TEMPLATE_OPENAI_API_KEY=project-key\nTEMPLATE_OPENAI_MODEL=project-model\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=environment_file)

    assert settings.openai_api_key is not None
    assert settings.openai_api_key.get_secret_value() == "project-key"
    assert settings.openai_model == "project-model"


def test_settings_parse_environment_values_without_serializing_the_secret(
    monkeypatch,
) -> None:
    monkeypatch.setenv("TEMPLATE_OPENAI_API_KEY", "test-secret")
    monkeypatch.setenv("TEMPLATE_OPENAI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("TEMPLATE_OPENAI_MODEL", "compatible-model")
    monkeypatch.setenv("TEMPLATE_APP_LOG_LEVEL", "debug")
    monkeypatch.setenv("TEMPLATE_APP_LOG_FILE", "logs/backend.log")
    monkeypatch.setenv("TEMPLATE_APP_LOG_MESSAGE_PREVIEWS", "true")

    settings = Settings(_env_file=None)

    assert settings.openai_api_key is not None
    assert settings.openai_api_key.get_secret_value() == "test-secret"
    assert str(settings.openai_base_url) == "https://example.test/v1"
    assert settings.openai_model == "compatible-model"
    assert settings.app_log_level == "debug"
    assert str(settings.app_log_file) == "logs/backend.log"
    assert settings.app_log_message_previews is True
    assert "test-secret" not in repr(settings)


def test_settings_parse_authentication_configuration(monkeypatch) -> None:
    monkeypatch.setenv("TEMPLATE_APP_ENVIRONMENT", "production")
    monkeypatch.setenv("TEMPLATE_AUTH_JWT_SECRET", "a" * 32)
    monkeypatch.setenv("TEMPLATE_AUTH_COOKIE_SECURE", "true")
    monkeypatch.setenv(
        "TEMPLATE_AUTH_TRUSTED_ORIGINS",
        "https://app.example.test, https://admin.example.test ",
    )

    settings = Settings(_env_file=None)

    assert settings.app_environment == "production"
    assert settings.auth_jwt_secret is not None
    assert settings.auth_jwt_secret.get_secret_value() == "a" * 32
    assert settings.auth_cookie_secure is True
    assert settings.auth_trusted_origins == (
        "https://app.example.test",
        "https://admin.example.test",
    )
    assert "a" * 32 not in repr(settings)


def test_production_app_rejects_insecure_authentication_configuration() -> None:
    with pytest.raises(AuthenticationConfigurationError):
        create_app(
            Settings(
                _env_file=None,
                app_environment="production",
                auth_jwt_secret="x" * 32,
                auth_cookie_secure=False,
                auth_trusted_origins=("https://app.example.test",),
            )
        )
