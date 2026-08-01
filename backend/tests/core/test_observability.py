from __future__ import annotations

from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4

from app.config import Settings
from app.core.observability import (
    MASKED_TRACE_CONTENT,
    Observability,
    _mask_trace_content,
)


def _settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "_env_file": None,
        "langfuse_enabled": True,
        "langfuse_public_key": "pk-test",
        "langfuse_secret_key": "sk-test",
        "observability_hmac_secret": "hmac-test-secret",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_disabled_observability_is_a_no_op() -> None:
    observability = Observability(Settings(_env_file=None))

    assert observability.enabled is False
    assert observability.capture_content is False
    assert observability.create_callback_handler() is None
    observability.flush()


def test_incomplete_configuration_warns_and_does_not_create_a_client(
    monkeypatch,
) -> None:
    logger = Mock()
    monkeypatch.setattr("app.core.observability.LOGGER", logger)
    observability = Observability(
        Settings(_env_file=None, langfuse_enabled=True, langfuse_public_key="pk-test")
    )

    assert observability.enabled is False
    logger.warning.assert_called_once_with("langfuse_disabled_incomplete_configuration")


def test_pseudonymous_user_id_is_deterministic_and_does_not_contain_uuid(
    monkeypatch,
) -> None:
    monkeypatch.setattr(Observability, "_create_client", lambda self: None)
    user_id = UUID("12345678-1234-5678-1234-567812345678")
    observability = Observability(_settings())

    pseudonym = observability.pseudonymous_user_id(user_id)

    assert pseudonym == observability.pseudonymous_user_id(user_id)
    assert pseudonym is not None
    assert pseudonym.startswith("hmac-sha256:")
    assert str(user_id) not in pseudonym


def test_production_forces_content_capture_off_and_installs_mask(monkeypatch) -> None:
    langfuse = Mock()
    monkeypatch.setattr("app.core.observability.Langfuse", langfuse)

    observability = Observability(
        _settings(app_environment="production", langfuse_capture_content=True)
    )

    assert observability.enabled is True
    assert observability.capture_content is False
    assert langfuse.call_args.kwargs["mask"] is _mask_trace_content


def test_development_content_capture_omits_mask_when_explicitly_enabled(
    monkeypatch,
) -> None:
    langfuse = Mock()
    monkeypatch.setattr("app.core.observability.Langfuse", langfuse)

    observability = Observability(_settings(langfuse_capture_content=True))

    assert observability.enabled is True
    assert observability.capture_content is True
    assert langfuse.call_args.kwargs["mask"] is None


def test_mask_redacts_every_callback_payload() -> None:
    safe_metadata = {
        "conversation_id": "conversation",
        "correlation_id": "correlation",
        "execution_kind": "chat",
        "model": "gpt-4.1-mini",
    }

    assert (
        _mask_trace_content(data={"messages": ["secret prompt"]})
        == MASKED_TRACE_CONTENT
    )
    assert _mask_trace_content(data=safe_metadata) == MASKED_TRACE_CONTENT


def test_callback_and_flush_failures_are_contained(monkeypatch) -> None:
    langfuse = Mock()
    logger = Mock()
    langfuse.return_value.flush.side_effect = RuntimeError("network unavailable")
    monkeypatch.setattr("app.core.observability.Langfuse", langfuse)
    monkeypatch.setattr("app.core.observability.LOGGER", logger)
    monkeypatch.setattr(
        "app.core.observability.CallbackHandler", Mock(side_effect=RuntimeError())
    )
    observability = Observability(_settings())

    assert observability.create_callback_handler() is None
    observability.flush()

    logger.warning.assert_any_call("langfuse_callback_unavailable")
    logger.warning.assert_any_call("langfuse_flush_failed")


def test_execution_sets_explicit_safe_trace_attributes_and_completes(
    monkeypatch,
) -> None:
    client = Mock()
    span = Mock()
    span_scope = MagicMock()
    span_scope.__enter__.return_value = span
    client.start_as_current_span.return_value = span_scope
    attribute_scope = MagicMock()
    callback = Mock()
    monkeypatch.setattr("app.core.observability.Langfuse", Mock(return_value=client))
    monkeypatch.setattr(
        "app.core.observability.propagate_attributes",
        Mock(return_value=attribute_scope),
    )
    monkeypatch.setattr(
        "app.core.observability.CallbackHandler", Mock(return_value=callback)
    )
    observability = Observability(_settings())
    owner_id = UUID("12345678-1234-5678-1234-567812345678")
    conversation_id = uuid4()
    thread_id = uuid4()

    observation = observability.start_execution(
        owner_id=owner_id,
        conversation_id=conversation_id,
        thread_id=thread_id,
        execution_kind="resume",
    )
    observation.complete(
        outcome="completed", duration_ms=42, token_count=3, event_count=4
    )

    metadata = span.update_trace.call_args.kwargs["metadata"]
    assert observation.callbacks == [callback]
    assert span.update_trace.call_args.kwargs[
        "user_id"
    ] == observability.pseudonymous_user_id(owner_id)
    assert span.update_trace.call_args.kwargs["session_id"] == str(thread_id)
    assert metadata["conversation_id"] == str(conversation_id)
    assert metadata["execution_kind"] == "resume"
    assert metadata["correlation_id"] == observation.correlation_id
    assert str(owner_id) not in metadata.values()
    span.update.assert_called_once_with(
        metadata={
            "outcome": "completed",
            "duration_ms": 42,
            "token_count": 3,
            "event_count": 4,
        }
    )
    span_scope.__exit__.assert_called_once_with(None, None, None)
    attribute_scope.__exit__.assert_called_once_with(None, None, None)
