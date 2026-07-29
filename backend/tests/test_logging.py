from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.config import Settings
from app.core.logging import APPLICATION_LOGGER_NAME, configure_logging


def test_configure_logging_uses_only_terminal_output_when_file_is_disabled(
    tmp_path: Path,
) -> None:
    logger = configure_logging(Settings(_env_file=None, app_log_file=None))

    assert logger.name == APPLICATION_LOGGER_NAME
    assert logger.propagate is False
    assert len(logger.handlers) == 1
    assert isinstance(logger.handlers[0], logging.StreamHandler)
    assert not any(tmp_path.iterdir())


def test_configure_logging_adds_a_rotating_file_handler_when_enabled(
    tmp_path: Path,
) -> None:
    log_file = tmp_path / "nested" / "backend.log"
    logger = configure_logging(Settings(_env_file=None, app_log_file=log_file))

    file_handlers = [
        handler
        for handler in logger.handlers
        if isinstance(handler, RotatingFileHandler)
    ]
    assert len(file_handlers) == 1

    logger.info("stream_completed request_id=req_123")
    for handler in file_handlers:
        handler.flush()

    assert log_file.read_text(encoding="utf-8").endswith(
        "INFO     app stream_completed request_id=req_123\n"
    )


def test_configure_logging_replaces_handlers_on_repeated_setup(tmp_path: Path) -> None:
    log_file = tmp_path / "backend.log"
    settings = Settings(_env_file=None, app_log_file=log_file)

    first_logger = configure_logging(settings)
    second_logger = configure_logging(settings)

    assert first_logger is second_logger
    assert len(second_logger.handlers) == 2
    assert (
        sum(
            isinstance(handler, RotatingFileHandler)
            for handler in second_logger.handlers
        )
        == 1
    )
