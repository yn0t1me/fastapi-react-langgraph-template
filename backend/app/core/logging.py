"""Standard-library logging configuration for the backend."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.config import Settings

APPLICATION_LOGGER_NAME = "app"
DEFAULT_LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s %(message)s"
DEFAULT_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MAX_LOG_FILE_BYTES = 5 * 1024 * 1024
LOG_FILE_BACKUP_COUNT = 3


def configure_logging(settings: Settings) -> logging.Logger:
    """Configure the application logger with terminal and optional rotating output.

    Replacing handlers instead of appending them keeps reloads and repeated test
    setup from duplicating each emitted log line.
    """

    logger = logging.getLogger(APPLICATION_LOGGER_NAME)
    logger.setLevel(_resolve_log_level(settings.app_log_level))
    logger.propagate = False

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(DEFAULT_LOG_FORMAT, datefmt=DEFAULT_DATE_FORMAT)
    terminal_handler = logging.StreamHandler()
    terminal_handler.setFormatter(formatter)
    logger.addHandler(terminal_handler)

    if settings.app_log_file is not None:
        logger.addHandler(_create_file_handler(settings.app_log_file, formatter))

    return logger


def _resolve_log_level(log_level: str) -> int:
    """Return a valid stdlib level, falling back to INFO for invalid local input."""

    resolved_level = logging.getLevelName(log_level.upper())
    return resolved_level if isinstance(resolved_level, int) else logging.INFO


def _create_file_handler(
    path: Path, formatter: logging.Formatter
) -> RotatingFileHandler:
    """Create an opt-in rotating file handler, including a nested local directory."""

    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        path,
        maxBytes=MAX_LOG_FILE_BYTES,
        backupCount=LOG_FILE_BACKUP_COUNT,
        encoding="utf-8",
    )
    handler.setFormatter(formatter)
    return handler
