from __future__ import annotations

from pathlib import Path

from app.config import Settings


def test_settings_use_safe_defaults_without_a_local_environment_file(
    monkeypatch,
) -> None:
    for name in (
        "OPENAI_API_KEY",
        "OPENAI_BASE_URL",
        "OPENAI_MODEL",
        "APP_LOG_LEVEL",
        "APP_LOG_FILE",
        "APP_LOG_MESSAGE_PREVIEWS",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(_env_file=None)

    assert settings.openai_api_key is None
    assert settings.openai_base_url is None
    assert settings.openai_model == "gpt-4.1-mini"
    assert settings.app_log_level == "INFO"
    assert settings.app_log_file is None
    assert settings.app_log_message_previews is False


def test_settings_treat_blank_optional_environment_values_as_unset(
    monkeypatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("OPENAI_BASE_URL", "")
    monkeypatch.setenv("APP_LOG_FILE", "")

    settings = Settings(_env_file=None)

    assert settings.openai_api_key is None
    assert settings.openai_base_url is None
    assert settings.app_log_file is None


def test_settings_read_values_from_an_environment_file(tmp_path: Path) -> None:
    environment_file = tmp_path / ".env"
    environment_file.write_text(
        "OPENAI_MODEL=local-compatible-model\nAPP_LOG_LEVEL=WARNING\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=environment_file)

    assert settings.openai_model == "local-compatible-model"
    assert settings.app_log_level == "WARNING"


def test_settings_parse_environment_values_without_serializing_the_secret(
    monkeypatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-secret")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("OPENAI_MODEL", "compatible-model")
    monkeypatch.setenv("APP_LOG_LEVEL", "debug")
    monkeypatch.setenv("APP_LOG_FILE", "logs/backend.log")
    monkeypatch.setenv("APP_LOG_MESSAGE_PREVIEWS", "true")

    settings = Settings(_env_file=None)

    assert settings.openai_api_key is not None
    assert settings.openai_api_key.get_secret_value() == "test-secret"
    assert str(settings.openai_base_url) == "https://example.test/v1"
    assert settings.openai_model == "compatible-model"
    assert settings.app_log_level == "debug"
    assert str(settings.app_log_file) == "logs/backend.log"
    assert settings.app_log_message_previews is True
    assert "test-secret" not in repr(settings)
