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

## Scenario: Langfuse Conversation Execution Tracing

### 1. Scope / Trigger

Optional Langfuse Cloud tracing instruments only authenticated durable
conversation `chat/stream` and `resume/stream`. It complements local application
logging; it never becomes the source of truth for messages or checkpoints.

### 2. Signatures

```dotenv
TEMPLATE_LANGFUSE_ENABLED=false
TEMPLATE_LANGFUSE_PUBLIC_KEY=
TEMPLATE_LANGFUSE_SECRET_KEY=
TEMPLATE_LANGFUSE_HOST=
TEMPLATE_LANGFUSE_CAPTURE_CONTENT=false
TEMPLATE_OBSERVABILITY_HMAC_SECRET=
```

`Observability.start_execution(owner_id, conversation_id, thread_id,
execution_kind)` returns a best-effort root trace/callback context. The graph
config merges its `callbacks` field with the existing server-owned
`thread_config(thread_id)` and `recursion_limit`.

### 3. Contracts

- Langfuse credentials and HMAC secret are backend-only `SecretStr` settings;
  incomplete/disabled configuration creates no exporter.
- The Langfuse user dimension is deterministic HMAC-SHA-256 of the internal
  user UUID. It is stable for one deployment but not reversible from Cloud data.
- A trace uses the server `thread_id` as session and only safe metadata:
  `conversation_id`, `chat`/`resume`, model, environment and correlation ID.
- Development sends model/tool content only with explicit enabled capture.
  Production always masks callback payloads, regardless of configuration.
- Local logs may include correlation ID, execution kind, outcome, duration and
  counts. They must not include raw conversation/user identifiers or content.

### 4. Validation & Error Matrix

| Condition | Trace behavior | Chat behavior |
| --- | --- | --- |
| Disabled/incomplete credentials | No-op, safe warning for incomplete enabled config | Unchanged |
| SDK/callback/start/complete/flush failure | Safe local warning, no propagated exception | Unchanged |
| Development explicit capture | Model/tool input-output allowed in Cloud | Unchanged |
| Production capture requested | Callback payload redacted | Unchanged |
| Chat/Resume success/failure/cancel | `completed`/safe failure/`interrupted` outcome with safe counters | Existing SSE/draft contract |

### 5. Good / Base / Bad Cases

- Good: one execution trace per durable Chat or Resume; keep checkpoints and
  callbacks in the same runnable config without exposing content in local logs.
- Base: use a generated correlation ID to connect local diagnostics to Cloud.
- Bad: trace the legacy stateless endpoint, pass email/raw UUID/cookies to
  Langfuse, rely on trace data for recovery, or let exporter errors enter SSE.

### 6. Tests Required

- Assert production forces capture off and all callback data is redacted.
- Assert HMAC pseudonyms contain no raw UUID and root trace attributes include
  only safe user/session/conversation/execution fields.
- Fake graph/service tests must assert callback insertion preserves stored
  `thread_id`, recursion limit, durable draft status and SSE sequence.
- No automated test contacts Langfuse Cloud or uses actual Cloud credentials.

### 7. Wrong vs Correct

```python
# Wrong: a Cloud exporter failure becomes a user-visible stream failure.
callback = CallbackHandler(public_key=public_key)
await graph.astream(input_value, config={"callbacks": [callback]})

# Correct: observability is injected and every SDK operation is best effort.
observation = observability.start_execution(...)
await graph.astream(
    input_value,
    config={**thread_config(conversation.thread_id), "callbacks": observation.callbacks},
)
```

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
