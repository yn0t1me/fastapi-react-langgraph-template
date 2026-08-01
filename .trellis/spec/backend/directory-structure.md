# Directory Structure

## Scope / Trigger

Durable chat crosses HTTP/SSE, ownership, database, graph and provider
boundaries. Keep them separate so a future auth adapter or provider does not
move persistence/graph knowledge into routes or the browser.

## Directory Layout

```text
backend/
  alembic/                 # application-owned schema migrations
  app/
    api/                   # routers plus HTTP/SSE serialization
      routes/chat.py       # generic SSE relay and legacy stateless example
      routes/auth.py       # cookies, auth and device-session HTTP boundary
      routes/conversations.py # verified-user conversation HTTP boundary
    api/dependencies/       # access JWT and CSRF dependencies
    core/                  # shared errors, logging and optional observability
    db/                    # engine/session, ORM models, repositories, saver lifecycle
      checkpoint_setup.py  # explicit `python -m` LangGraph schema bootstrap
    graphs/                # LangGraph construction and model adapter
    schemas/               # Pydantic public API contracts
    services/              # framework-independent chat/conversation use cases
    tools/                 # explicit, safe LangChain tools
    config.py              # typed TEMPLATE_ settings and .env loading
    main.py                # FastAPI application factory; no schema mutation
  tests/                   # unit/API tests; `tests/integration/` needs PostgreSQL
```

## Contracts

- Routes validate Pydantic input, resolve auth/service dependencies and format
  HTTP/SSE only. `conversations.py` must not implement database queries or
  construct client-controlled owner or `thread_id`s.
- `services/authentication_service.py` owns login, rotation/replay and device
  family lifecycle; auth schemas expose only safe user/session DTOs.
- `services/conversation_service.py` owns user/draft/status lifecycle and calls
  repositories plus an injected checkpointed graph factory. It does not depend
  on FastAPI `Request`.
- `core/observability.py` owns optional Langfuse setup, HMAC user
  pseudonymization, root-trace lifecycle and exporter failure isolation.
  `main.py` creates it once as app state; `conversations.py` injects it into
  `ConversationService`. Routes do not construct callbacks or write trace data.
- `db/repositories.py` owns owner-scoped persistence queries; `db/checkpointer.py`
  owns saver context/thread configuration; `db/checkpoint_setup.py` is the sole
  command path that calls `AsyncPostgresSaver.setup()`.
- Graph builders accept an injectable model and optional checkpointer. Provider
  setup remains lazy after request validation, not at import/health-check time.
- All public routes stay under `/api/v1`; old stateless `/chat/stream` is a
  compatibility example, while new work uses `/conversations`.

## Good / Base / Bad Cases

- Good: a route delegates a typed one-turn request to `ConversationService`,
  which receives a server-fetched conversation and its durable `thread_id`.
- Base: add a public request/response model under `schemas/` and update service
  and route tests in the same change.
- Bad: call `ChatOpenAI`, `saver.setup()`, SQLAlchemy queries, or raw provider
  exception formatting directly inside a route.
- Bad: create a Langfuse client per token, pass browser identity/credentials to
  tracing, or replace the checkpoint `thread_config` when adding callbacks.

## Tests Required

- Unit-test repositories/services with fakes for lifecycle and ownership.
- API-boundary-test headers, safe not-found, SSE framing and disconnect closure.
- Test observability with fakes: callback config must preserve the stored
  `thread_id` and recursion limit, while no unit test contacts Langfuse Cloud.
- Keep ordinary tests free of live Provider/database requirements; put real DB
  behavior under `tests/integration/` and marker `integration`.

## Wrong vs Correct

```python
# Wrong: route lets request data choose checkpoint namespace.
config = {"configurable": {"thread_id": request.thread_id}}

# Correct: service uses the ownership-scoped stored record.
conversation = await service.get(owner_id, conversation_id)
config = thread_config(conversation.thread_id)
```
