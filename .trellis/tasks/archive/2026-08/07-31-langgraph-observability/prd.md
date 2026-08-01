# LangGraph execution observability

## Goal

Make each authenticated conversation chat or Resume execution diagnosable across
FastAPI, the LangGraph graph, model/tool activity, streaming completion, failure
and client cancellation, without exposing credentials or full conversation
content.

## Confirmed Context

- Conversation chat and Resume are owner-scoped `POST` SSE endpoints. Their
  durable graph has a server-owned LangGraph `thread_id` and PostgreSQL
  checkpointer; the route delegates its stream lifecycle to
  `ConversationService`.
- The current graph is `model -> tools? -> model -> END`. The only tool is the
  read-only `get_template_info`; graph streaming uses `messages` mode and a
  recursion limit of 12.
- Application logging currently uses standard-library, human-readable terminal
  logging with an optional rotating file. Existing project rules prohibit
  logging API keys, cookies, tokens, credentials, full request bodies, complete
  chat messages, full model output and raw provider responses.
- The product currently has no deployment/observability vendor integration and
  does not expose diagnostic execution information in its browser UI or API.

## Requirements

- Associate one execution with its conversation and LangGraph run/thread while
  preserving the existing cookie-authenticated, owner-scoped API contract.
- Capture useful lifecycle timing and outcome data for normal chat, Resume,
  tool/model activity, successful completion, safe provider/graph failure and
  client cancellation.
- Preserve the current privacy boundary: observability must not collect
  credentials, cookies, JWTs, CSRF values or raw provider payloads. Full model
  input/output capture is permitted only for explicitly enabled development
  tracing, so developers can diagnose model behavior.
- Avoid changing SSE events, durable conversation/message semantics, or the
  current user-facing safe-error contract unless an explicitly approved design
  requires a compatible additive field.
- Use Langfuse Cloud as the trace destination. Development trace content is
  therefore sent to the configured Langfuse Cloud project; its project access
  controls are part of the development-data boundary.
- Support tracing configuration in both environments: development may capture
  full model input/output only when an explicit content-capture switch is on;
  production tracing must force content capture off while retaining safe
  execution metadata.
- Trace only the authenticated, durable conversation `chat/stream` and
  `resume/stream` executions. The legacy stateless `/api/v1/chat/stream`
  endpoint is intentionally abandoned and excluded from this scope.
- Include a stable, non-email user dimension in Langfuse trace metadata so
  operators can filter and aggregate executions by user. Do not send email or
  other directly readable profile data.
- Derive that dimension as a deterministic, deployment-keyed HMAC of the
  internal user UUID. The HMAC secret is backend-only and never reaches
  Langfuse, logs or the browser.
- Missing/invalid Langfuse configuration, transport errors, or tracing SDK
  failures must not stop a chat or Resume execution. They may produce only
  safe local operational diagnostics.

## Acceptance Criteria

- [ ] With valid Langfuse Cloud settings, each successful authenticated
  conversation chat and Resume produces one trace with nested graph/model/tool
  observations, a `chat` or `resume` execution identity, stable pseudonymous
  user filtering and stable thread/session grouping.
- [ ] With development content capture explicitly enabled, developers can view
  the model input/output required to diagnose an execution in Langfuse Cloud.
- [ ] In production, content capture is disabled even when its configuration
  setting requests it; safe trace structure remains available.
- [ ] Trace metadata and local operational logs contain no email, raw user UUID,
  conversation text, assistant text, Cookie/JWT/CSRF/auth values, passwords,
  provider API keys, request headers or raw provider responses.
- [ ] Disabled, incomplete or failing Langfuse tracing cannot change the normal
  SSE sequence, successful persistence, safe error behavior, cancellation, or
  interruption behavior of conversation chat/Resume.
- [ ] The graph retains its current server-owned checkpoint `thread_id` and
  recursion limit, and the legacy stateless `/api/v1/chat/stream` endpoint is
  not instrumented or otherwise changed.
- [ ] The backend's format, lint, type, unit/API and integration checks pass;
  tests do not call Langfuse Cloud or require actual Cloud credentials.

## Out of Scope

- Changing the agent graph or adding write-capable tools.
- Capturing content in production or exporting any provider/authentication
  secrets to Langfuse.
- General production deployment, metrics/alerting, or unrelated account work.
- Observing, maintaining or expanding the legacy stateless chat endpoint.

## Planning Status

All product-scope decisions currently known are resolved. Implementation still
requires a fresh review and explicit approval of the final planning summary.
