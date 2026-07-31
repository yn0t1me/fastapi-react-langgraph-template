# Technical Design: FastAPI React LangGraph Template

## Architecture

The repository is split into two independently runnable applications:

```text
frontend/ (Vite, React, TypeScript, pnpm)
  browser-memory chat state
  POST /api/v1/chat/stream with streaming response reader
        |
        v
backend/ (FastAPI, Python, uv)
  request validation -> LangGraph agent -> SSE response
                              |
                              v
                    OpenAI-compatible API
                    optional safe local tool
```

FastAPI is the only provider-key and LangGraph boundary. The React client
never receives provider credentials and does not contain graph-specific code.

## Backend Boundaries

- `app/config`: typed settings loaded from `backend/.env`, with values for API
  key, optional base URL, model, and logging. The module reports configuration
  failures without leaking secrets, and configures standard-library logging.
- `app/api`: FastAPI routes and Pydantic request/response/SSE event contracts.
  It owns HTTP status behavior, SSE framing, and disconnect/cancellation
  handling. Local Vite requests use the `/api` proxy, so v1 adds no CORS
  middleware.
- `app/graphs`: graph state, model adapter, safe tool registration, and graph
  construction. It remains independent of FastAPI request objects.
- `app/services`: maps validated chat history into graph messages and maps
  graph stream events to the public SSE event protocol.

The client submits an ordered list of user and assistant messages. The server
validates role, content, non-empty latest user message, message count, and
content limits. Server state exists only for the request; no checkpointer or
database is configured.

## Graph Behavior

The graph uses a message-state reducer. The model node is bound to one safe
demonstration tool. Conditional routing checks for model tool calls: no tool
call ends the graph; otherwise a tool node runs and returns its result to the
model node. The tool returns deterministic, read-only template reference data
and cannot execute commands, read project files, call arbitrary URLs, or write
state outside the graph.

The graph uses the configured OpenAI-compatible client. `TEMPLATE_OPENAI_BASE_URL`
is optional and permits compatible services; `TEMPLATE_OPENAI_API_KEY` and a
model setting are loaded from `.env`. The `TEMPLATE_` prefix prevents a global
system `OPENAI_API_KEY` from overriding project configuration.

## Streaming Contract

The route is `POST /api/v1/chat/stream`. Its response has
`Content-Type: text/event-stream`, `Cache-Control: no-cache`, and proxy-safe
streaming headers. Since the browser `EventSource` API is GET-only, the React
client uses `fetch` and consumes the response body as a `ReadableStream`.

Server events are newline-delimited SSE frames with an explicit event type:

| Event | Data | Meaning |
|---|---|---|
| `token` | JSON with text | Append assistant text to the pending message. |
| `error` | JSON with safe code/message | Finish the pending message as failed. |
| `done` | JSON object | Complete the stream successfully. |

The frontend creates an empty assistant message before consuming `token`
events. It holds an `AbortController` for the active request, disables send
while active, and exposes Stop. On cancellation it retains already appended
content and returns the composer to an idle state. Malformed frames and
non-success HTTP responses receive a visible client-safe error.

## Configuration and Repository Hygiene

- Commit `backend/.env.example`, never `backend/.env`.
- `.gitignore` ignores real `.env` files, virtual environments, Node modules,
  test/build output, and local editor artifacts as appropriate.
- `backend/pyproject.toml` plus `backend/uv.lock` define Python dependencies.
- `frontend/package.json` declares its `packageManager`; `frontend/pnpm-lock.yaml`
  is committed. Documentation begins with Corepack setup.

## Logging and Future Observability

The backend configures Python's standard-library `logging` in one module. It
uses a readable terminal handler by default, and optionally adds a
size-limited `RotatingFileHandler` when an explicit `.env` path is set. Local
log paths are Git-ignored. Lifecycle logs carry an opaque request ID, event
name, message count, duration, stream outcome, and safe tool name. They never
include credentials, authorization values, full messages, full request bodies,
or full model responses. Bounded message previews are explicitly opt-in and
off by default.

The first milestone does not install a third-party LLM observability SDK or
send traces externally. Langfuse is the preferred future integration because
it can remain framework-agnostic and self-hosted; its integration belongs
behind an observability adapter when tracing is actually required.

## Development and Future Compatibility

The documented development path runs `uv run` and `pnpm dev` in separate host
terminals. This preserves direct logs, debugger support, and reload behavior.
No Docker Compose file is necessary while the first milestone has no service
dependencies. A later persistence module can introduce Compose-managed
PostgreSQL, a persistence adapter behind `app/services`, and a LangGraph
checkpointer without changing the frontend stream contract.

## Code Conventions

Python targets 3.12. Source files, functions, variables, and modules use
`snake_case`; classes and Pydantic models use `PascalCase`; constants use
`UPPER_SNAKE_CASE`. Public functions and all cross-layer interfaces use
explicit type annotations. Ruff owns formatting and linting; mypy checks the
application package. Routes stay thin: they validate HTTP input and delegate
to services, while graph construction remains independent from FastAPI.

TypeScript runs with `strict` enabled. Components, prop types, and type aliases
use `PascalCase`; values and functions use `camelCase`; hooks begin with `use`.
No `any` or unchecked assertion is allowed at API boundaries. ESLint catches
React/hook issues and Prettier owns formatting. Tailwind utility strings may be
conditional only through the shared `cn` helper; repeated visual patterns are
semantic components, not duplicated utility blocks.

Tests name behavior rather than implementation details and do not depend on
timing sleeps, live providers, a real API key, or global mutable conversation
state. Backend tests use Pytest/HTTPX and mocked graph/model streams;
frontend tests use Vitest/React Testing Library and mocked `fetch` streams.

## Validation and Failure Behavior

- Backend tests mock the model/graph stream and verify input validation, SSE
  event framing, completion, safe errors, and tool-routing behavior.
- Frontend tests mock `fetch` streaming and verify message accumulation,
  send lockout, cancel behavior, and API-error presentation.
- Unit checks must not call a real provider or require a real API key.
- Backend health reports process availability without triggering a model
  invocation. Missing provider configuration is detected only when a chat graph
  is requested and becomes a safe SSE configuration error.

## Rollback

All initial work is additive because no existing application is present. If the
streaming integration proves problematic, retaining the API client, graph, and
chat state while replacing only the route/stream adapter is the narrow rollback
point. No persisted state or database migration requires reversal.
