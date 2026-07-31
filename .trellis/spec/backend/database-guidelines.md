# Database Guidelines

## Scenario: PostgreSQL Conversations and LangGraph Checkpoints

### 1. Scope / Trigger

The template persists visible conversations/messages and LangGraph graph state
in local PostgreSQL. It must survive refresh and backend restart without
turning browser identifiers into trusted authentication or letting application
schema setup happen implicitly during FastAPI startup.

### 2. Signatures

- Development infrastructure: `docker compose up -d postgres`
- Application schema: `cd backend && uv run alembic upgrade head`
- LangGraph schema: `cd backend && uv run python -m app.db.checkpoint_setup`
- Application URL: `TEMPLATE_POSTGRES_URL=postgresql+asyncpg://...`
- Checkpoint URL: `TEMPLATE_CHECKPOINT_POSTGRES_URL=postgresql://...`
- Repository lookup/mutation boundary: `(owner_id: UUID, conversation_id: UUID)`
- Saver deletion: `await AsyncPostgresSaver.adelete_thread(str(thread_id))`

`users` owns normalized unique email and Argon2id hash. `refresh_sessions` owns
only opaque-token SHA-256 digests, user/family/parent UUIDs, expiry/rotation/
revocation metadata and sanitized user-agent text. `conversations` owns UUID
`id`, user foreign-key `owner_id`, server-owned stable UUID
`thread_id`, `title`, and timestamps. `messages` owns UUID `id`, its conversation
foreign key with DB cascade, `user|assistant` role, `complete|streaming|interrupted`
status, content, and timestamps. Visible message history orders by
`created_at, id`, because timestamps alone can tie.

### 3. Contracts

- Docker Compose owns only local PostgreSQL (`postgres:16-alpine`, named
  `postgres_data` volume, loopback-only `127.0.0.1:5432` binding). FastAPI and
  Vite remain host processes.
- SQLAlchemy async sessions use the `asyncpg` URL. `AsyncPostgresSaver` uses
  the separate psycopg-compatible URL. Do not attempt to share one URL syntax.
- Alembic owns application schema only. `AsyncPostgresSaver.setup()` owns
  checkpoint schema only, and is called only by `app.db.checkpoint_setup`.
  Neither setup runs from FastAPI lifespan/startup code.
- Every conversation repository read/update/delete takes verified user UUID and
  conversation ID together. A supplied conversation/family ID by itself never
  grants access.
- The authentication migration refuses a nonempty old anonymous `conversations`
  table. Developers explicitly export/reset local data; never claim or guess a
  local owner UUID for an account.
- A new conversation gets `New conversation` and a server-generated `thread_id`.
  First user input updates the title to normalized first 60 characters.
- Persist user input immediately, create an `assistant/streaming` draft before
  graph output, then flush text no less often than 256 characters or 0.5 seconds.
  Completion becomes `complete`; cancellation, disconnect, or graph failure
  becomes `interrupted` while retaining text/checkpoint.
- Permanent deletion removes application data and all saver rows for the stored
  `thread_id`. These use separate DB APIs: do not report success until both
  finish, and preserve/diagnose an exception for manual recovery if checkpoint
  deletion fails after application rows committed.

### 4. Validation & Error Matrix

| Condition | Required result |
| --- | --- |
| Missing `TEMPLATE_POSTGRES_URL` for app persistence | Configuration failure; do not silently use memory/global state. |
| Legacy anonymous conversations when auth migration runs | Fail with explicit reset/export instruction; do not silently delete or claim data. |
| Missing checkpoint URL for graph work | Raise `CheckpointerConfigurationError`; do not create checkpoint tables automatically. |
| Migration/checkpoint tables not bootstrapped | Operator-visible database failure; startup must not repair schema. |
| Owner and conversation do not match | Service/API treats it as not found; never reveal cross-owner existence. |
| Stream cancellation/disconnect | Close the async generator and persist current draft as `interrupted`. |
| Delete succeeds for app rows but saver deletion fails | Return failure/log server diagnostics; do not claim full permanent deletion. |

### 5. Good / Base / Bad Cases

- Good: `docker compose up -d postgres`, then `alembic upgrade head`, then
  `python -m app.db.checkpoint_setup`, before running a persistence flow.
- Base: ordinary unit tests use repository/saver fakes; PostgreSQL tests are
  explicitly marked `integration`.
- Bad: calling `saver.setup()` in a route/lifespan hook, using process-global
  lists for conversation state, or using client-selected arbitrary thread IDs.

### 6. Tests Required

- Unit/API tests cover authenticated user-scoped lookup, refresh rotation/replay
  family revocation, status transitions, deterministic history, title
  normalization, bounded draft flush and cancellation.
- Integration tests run against Compose PostgreSQL with
  `uv run pytest -o addopts="" -m integration`; prove checkpoint durability
  across independently opened savers and `adelete_thread` deletion.
- Normal `uv run pytest` remains Docker-free and deselects integration tests.

### 7. Wrong vs Correct

```python
# Wrong: client controls graph state or anonymous owner identity.
await saver.setup()
config = {"configurable": {"thread_id": request.thread_id}}

# Correct: explicit operator bootstrap and server-owned thread lookup.
uv run python -m app.db.checkpoint_setup
conversation = await repository.get_conversation(verified_user_id, conversation_id)
config = thread_config(conversation.thread_id)
```
