"""Best-effort Langfuse configuration isolated from application execution."""

from __future__ import annotations

import hashlib
import hmac
import logging
from collections.abc import Callable
from typing import Any
from uuid import UUID

from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

from app.config import Settings

LOGGER = logging.getLogger("app.observability")
MASKED_TRACE_CONTENT = "<redacted>"

type LangfuseMask = Callable[..., Any]


class Observability:
    """Create optional Langfuse facilities without affecting chat availability."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = self._create_client()

    @property
    def enabled(self) -> bool:
        """Whether a fully configured Langfuse client is available."""

        return self._client is not None

    @property
    def capture_content(self) -> bool:
        """Expose the effective, rather than requested, content policy."""

        return self._settings.langfuse_capture_content_enabled

    def pseudonymous_user_id(self, user_id: UUID) -> str | None:
        """Return a stable Langfuse-safe user dimension without exposing the UUID."""

        secret = self._secret_value(self._settings.observability_hmac_secret)
        if secret is None:
            return None

        digest = hmac.new(
            secret.encode("utf-8"), user_id.bytes, hashlib.sha256
        ).hexdigest()
        return f"hmac-sha256:{digest}"

    def create_callback_handler(self) -> CallbackHandler | None:
        """Create a LangChain callback only when this adapter has an exporter."""

        if self._client is None:
            return None

        public_key = self._secret_value(self._settings.langfuse_public_key)
        if public_key is None:
            return None

        try:
            return CallbackHandler(public_key=public_key)
        except Exception:
            LOGGER.warning("langfuse_callback_unavailable")
            return None

    def flush(self) -> None:
        """Best-effort exporter flush that must never interrupt an application flow."""

        if self._client is None:
            return

        try:
            self._client.flush()
        except Exception:
            LOGGER.warning("langfuse_flush_failed")

    def _create_client(self) -> Langfuse | None:
        if not self._settings.langfuse_enabled:
            return None

        public_key = self._secret_value(self._settings.langfuse_public_key)
        secret_key = self._secret_value(self._settings.langfuse_secret_key)
        hmac_secret = self._secret_value(self._settings.observability_hmac_secret)
        if public_key is None or secret_key is None or hmac_secret is None:
            LOGGER.warning("langfuse_disabled_incomplete_configuration")
            return None

        try:
            return Langfuse(
                public_key=public_key,
                secret_key=secret_key,
                host=(
                    str(self._settings.langfuse_host)
                    if self._settings.langfuse_host is not None
                    else None
                ),
                environment=self._settings.app_environment,
                mask=None if self.capture_content else _mask_trace_content,
            )
        except Exception:
            LOGGER.warning("langfuse_disabled_initialization_failed")
            return None

    @staticmethod
    def _secret_value(value: Any) -> str | None:
        if value is None:
            return None
        secret = value.get_secret_value()
        return secret if secret.strip() else None


def _mask_trace_content(*, data: Any, **_: Any) -> Any:
    """Redact callback payloads; safe metadata uses explicit trace fields."""

    del data
    return MASKED_TRACE_CONTENT
