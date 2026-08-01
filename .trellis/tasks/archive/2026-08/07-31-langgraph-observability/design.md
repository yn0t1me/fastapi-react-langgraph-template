# Technical Design: Langfuse Cloud Execution Observability

## Goal and Scope

Instrument only the authenticated durable conversation executions:

- `POST /api/v1/conversations/{id}/chat/stream`
- `POST /api/v1/conversations/{id}/resume/stream`

Each invocation becomes one Langfuse trace with nested LangGraph/LangChain
observations for graph nodes, model generations and tool execution. The legacy
stateless `/api/v1/chat/stream` route stays untouched.

Langfuse is diagnostic telemetry rather than a source of business truth.
PostgreSQL remains responsible for conversation/message rows and LangGraph
checkpoints; FastAPI/SSE retains the existing user-visible event contract.

## Configuration and Privacy

Add backend-only `TEMPLATE_` settings:

| Setting | Purpose | Default |
| --- | --- | --- |
| `LANGFUSE_ENABLED` | Opt in to SDK creation/export. | `false` |
| `LANGFUSE_PUBLIC_KEY` | Langfuse Cloud project public key. | unset |
| `LANGFUSE_SECRET_KEY` | Langfuse Cloud project secret key. | unset |
| `LANGFUSE_HOST` | Cloud endpoint override, when necessary. | Langfuse SDK Cloud default |
| `LANGFUSE_CAPTURE_CONTENT` | Request capture of model/tool inputs and outputs. | `false` |
| `OBSERVABILITY_HMAC_SECRET` | Backend-only HMAC key for pseudonymous user IDs. | unset |

The effective content-capture policy is:

```text
enabled AND capture_content AND app_environment == development
```

Production always exports with content capture disabled, even if an operator
mistakenly sets `LANGFUSE_CAPTURE_CONTENT=true`. The Langfuse SDK's own content
masking/configuration is set consistently with that effective policy.

When tracing is enabled but keys or the HMAC secret are absent, the application
does not construct an exporter and continues without tracing. It emits one safe
local warning at setup rather than raising at startup or repeatedly disrupting
chat requests. SDK initialization, callback/export failures and flush errors
are similarly best-effort: they must never alter stream success, safe error,
cancel or interruption behavior.

The Langfuse project receives no email, raw internal user UUID, cookies, JWTs,
CSRF tokens, auth headers, passwords, provider API key, provider raw response,
or request headers. A deterministic HMAC-SHA-256 of the UUID, encoded without
the UUID, becomes Langfuse's `user_id`. The per-deployment secret never leaves
the backend. Rotating it intentionally starts a new external user identity.

## Trace Model

At the conversation-service boundary, start one root trace/span for each
execution and attach the Langfuse LangChain callback/configuration to the
existing `graph.astream` invocation. The callback then captures the nested
LangGraph/LangChain model/tool work without changing graph nodes or the SSE
serializer.

Root trace fields:

| Field | Value |
| --- | --- |
| name | `conversation.chat` or `conversation.resume` |
| user ID | HMAC pseudonymous user identifier |
| session ID | stable server `thread_id` string |
| metadata | `conversation_id`, execution kind, configured model name, app version/environment, and a generated correlation ID; never text or secrets |
| tags | stable safe tags such as `conversation`, `chat`/`resume` |

The generated correlation ID is also included in safe local lifecycle/error
logs. It is not added to API responses or SSE events. Langfuse's trace context
and callback are passed through the runnable `config` together with the
existing `thread_config` and recursion limit, preserving checkpoint behavior.

At stream termination, complete the root observation with one outcome:
`completed`, `interrupted` (cancel/disconnect), `provider_configuration_error`,
or `failed`. Include safe timing and token/event counters where they are known;
never derive logging payloads from streamed text. The callback provides native
generation usage/cost when the provider returns it.

## Application Boundaries

```text
authenticated owner + conversation + execution kind
                |
                v
ConversationService._stream_draft
  |-- create safe trace context and callback
  |-- graph.astream(existing input, existing checkpoint config + callbacks)
  |     `-- LangGraph/LangChain -> model / ToolNode -> Langfuse observations
  |
  |-- preserve existing draft persistence and typed SSE events
  `-- emit safe local lifecycle/error log with correlation ID
```

Create a small `app/core/observability.py` adapter rather than importing the
Langfuse SDK throughout routes/services. It owns configuration validation,
effective capture policy, HMAC pseudonym generation, callback/config creation,
root trace lifecycle and best-effort exception isolation. `create_app` creates
and stores this adapter beside `Settings`; the route supplies it when building
`ConversationService`. Tests inject a no-op/fake adapter.

## Compatibility, Operations and Rollback

- Add `langfuse` to the backend dependency set and lock it with `uv`. Use its
  current LangChain/LangGraph callback integration; do not hand-roll provider
  payload capture.
- Add commented placeholder variables and privacy notes to `backend/.env.example`
  and root/backend documentation. Actual Cloud keys remain only in ignored
  `backend/.env` or deployment secret management.
- No migration, schema change, API route, frontend change, or checkpointer
  setup change is needed.
- Disabling `LANGFUSE_ENABLED` provides an immediate configuration rollback.
  Already sent Cloud traces follow Langfuse project's retention/deletion rules.

## Validation Strategy

Database-free tests cover configuration defaults/effective production policy,
HMAC determinism and non-leakage, disabled/incomplete no-op behavior, callback
config metadata and every conversation terminal outcome. Fake graph tests must
show the existing input, `thread_id`, recursion limit, draft persistence and
SSE event sequence remain unchanged while tracing is enabled. No test contacts
Langfuse Cloud or needs real keys.

Run the existing backend format, lint, mypy, unit/API, and PostgreSQL
integration suites. Manually verify in a Langfuse Cloud development project
that one new turn and one Resume produce distinguishable traces with expected
nested observations and content policy.
