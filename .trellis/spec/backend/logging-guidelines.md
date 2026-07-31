# Logging Guidelines

## Scope / Trigger

Local host-process development needs readable terminal diagnostics without
turning prompts, provider responses, or credentials into an accidental log
store.

## Contracts

- Use Python standard-library `logging`, configured centrally in
  `app/core/logging.py`.
- `TEMPLATE_APP_LOG_LEVEL` controls the level and defaults to `INFO`.
- Terminal logging is always enabled. `TEMPLATE_APP_LOG_FILE` is optional; when
  set it uses a `RotatingFileHandler` (5 MiB per file, three backups).
- `TEMPLATE_APP_LOG_MESSAGE_PREVIEWS` is reserved for a future bounded,
  opt-in preview policy and currently must not be treated as permission to log
  full messages.

## Levels and Content

- `DEBUG`: local diagnostic metadata only.
- `INFO`: lifecycle milestones and safe outcomes.
- `WARNING`: recoverable unexpected conditions.
- `ERROR`: failures with `logger.exception(...)` where a traceback helps the
  local operator; client responses remain safe and generic.

Log event names, request/message counts, duration, stream outcome, and safe
tool names when needed. Never log API keys, authorization values, `.env`
contents, cookies, JWTs, refresh/CSRF values, password/password hashes, full
request bodies, complete chat messages, full model output, or raw provider
responses.

## Wrong vs Correct

```python
# Wrong
logger.info("provider key=%s prompt=%s", api_key, request.messages)

# Correct
logger.exception("chat_stream_failed")
```

## Tests Required

Test logging configuration/handler selection when it changes. Do not assert or
introduce secret-bearing log content merely to increase test coverage.
