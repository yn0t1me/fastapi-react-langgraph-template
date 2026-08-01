"""Best-effort Langfuse configuration isolated from application execution."""

from __future__ import annotations

import hashlib
import hmac
import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any
from uuid import UUID, uuid4

from langfuse import Langfuse, propagate_attributes
from langfuse.langchain import CallbackHandler

from app.config import Settings

LOGGER = logging.getLogger("app.observability")
MASKED_TRACE_CONTENT = "<redacted>"

type LangfuseMask = Callable[..., Any]
type LangfuseContextManager = AbstractContextManager[Any]


class ExecutionObservation:
    """One best-effort root observation for a durable conversation execution."""

    def __init__(
        self,
        *,
        client: Langfuse | None,
        callback: CallbackHandler | None,
        correlation_id: str,
        name: str,
        user_id: str | None,
        session_id: str,
        metadata: dict[str, str],
        tags: list[str],
    ) -> None:
        self.correlation_id = correlation_id
        self._callback = callback
        self._span: Any | None = None
        self._span_scope: LangfuseContextManager | None = None
        self._attributes_scope: LangfuseContextManager | None = None
        if client is not None:
            try:
                self._attributes_scope = propagate_attributes(
                    user_id=user_id,
                    session_id=session_id,
                    metadata=metadata,
                    tags=tags,
                    trace_name=name,
                )
                self._attributes_scope.__enter__()
                self._span_scope = client.start_as_current_span(name=name)
                self._span = self._span_scope.__enter__()
                self._span.update_trace(
                    user_id=user_id,
                    session_id=session_id,
                    metadata=metadata,
                    tags=tags,
                )
            except Exception:
                LOGGER.warning("langfuse_execution_unavailable")
                self._close_scopes()

    @property
    def callbacks(self) -> list[CallbackHandler]:
        """Return the active LangChain callback, if initialization succeeded."""

        return [self._callback] if self._callback is not None else []

    def complete(
        self, *, outcome: str, duration_ms: int, token_count: int, event_count: int
    ) -> None:
        """End this observation with safe lifecycle counters only."""

        try:
            if self._span is not None:
                self._span.update(
                    metadata={
                        "outcome": outcome,
                        "duration_ms": duration_ms,
                        "token_count": token_count,
                        "event_count": event_count,
                    }
                )
        except Exception:
            LOGGER.warning("langfuse_execution_completion_failed")
        finally:
            self._close_scopes()

    def _close_scopes(self) -> None:
        for scope_name in ("_span_scope", "_attributes_scope"):
            scope = getattr(self, scope_name)
            if scope is None:
                continue
            setattr(self, scope_name, None)
            try:
                scope.__exit__(None, None, None)
            except Exception:
                LOGGER.warning("langfuse_execution_close_failed")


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

    def start_execution(
        self,
        *,
        owner_id: UUID,
        conversation_id: UUID,
        thread_id: UUID,
        execution_kind: str,
    ) -> ExecutionObservation:
        """Start a safe root trace; a broken exporter yields a harmless no-op."""

        correlation_id = str(uuid4())
        name = f"conversation.{execution_kind}"
        metadata = {
            "conversation_id": str(conversation_id),
            "execution_kind": execution_kind,
            "model": self._settings.openai_model,
            "environment": self._settings.app_environment,
            "correlation_id": correlation_id,
        }
        return ExecutionObservation(
            client=self._client,
            callback=self.create_callback_handler(),
            correlation_id=correlation_id,
            name=name,
            user_id=self.pseudonymous_user_id(owner_id),
            session_id=str(thread_id),
            metadata=metadata,
            tags=["conversation", execution_kind],
        )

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
