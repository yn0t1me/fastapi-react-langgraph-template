# Technical Design: PostgreSQL Persistence and Durable Checkpoints

## Architecture

```text
Browser (Vite / React)
  localStorage: local_owner_id, active_conversation_id
  conversations API + message history API + POST SSE chat/resume
                  |
FastAPI
  owner-scoped route -> service -> repository (SQLAlchemy async)
                       -> compiled LangGraph + AsyncPostgresSaver
                  |
Docker Compose PostgreSQL
  application tables (Alembic) + LangGraph checkpoint tables (explicit setup)
```

FastAPI and Vite remain host-process services. Docker Compose runs only
PostgreSQL. The browser has no provider or database credentials.

## Data Model

### Application Tables

- `conversations`: UUID primary key, opaque `owner_id`, stable UUID `thread_id`,
  title, created/updated timestamps. Index `(owner_id, updated_at DESC)`.
- `messages`: UUID primary key, owning conversation foreign key with cascade,
  `role` (`user` or `assistant`), `status` (`complete`, `streaming`, or
  `interrupted`), text content, created/updated timestamps. Messages are ordered
  by creation timestamp and ID for deterministic history.

`owner_id` is an opaque development identifier, not a trusted identity claim.
Every repository operation takes owner ID and conversation ID together. It is a
replaceable boundary for future authenticated-user resolution.

### Checkpoint Tables

`AsyncPostgresSaver.setup()` owns LangGraph's checkpoint tables and upgrades.
It is invoked only through an explicit bootstrap command, never at FastAPI
startup. `adelete_thread(thread_id)` removes all checkpoint rows for permanent
conversation deletion.

## HTTP and SSE Contracts

All routes remain beneath `/api/v1`; owner ID uses one documented request
header, e.g. `X-Local-Owner-Id`. Missing/malformed IDs receive a safe JSON
validation error. A conversation not owned by the supplied owner is represented
as the same safe `404` response as an absent conversation.

| Route | Purpose |
|---|---|
| `GET /conversations` | List current owner's conversations, newest first. |
| `POST /conversations` | Create a `New conversation` with UUID `thread_id`. |
| `GET /conversations/{id}` | Read conversation metadata and visible messages. |
| `DELETE /conversations/{id}` | Permanently delete messages and checkpoints. |
| `POST /conversations/{id}/chat/stream` | Persist one new user turn and stream a new assistant draft. |
| `POST /conversations/{id}/resume/stream` | Resume the latest checkpoint for an interrupted answer. |

The two streaming routes preserve existing SSE `token`, `error`, `done` event
shapes. The browser must not send complete history; the graph receives only new
input against its persistent `thread_id`.

## Streaming and Recovery Lifecycle

1. Resolve the owner-scoped conversation and its `thread_id`.
2. For new chat, validate and persist the user row, populate title only if it is
   still `New conversation`, and create an empty `assistant/streaming` draft.
3. Invoke the compiled graph with the conversation's thread config. Resume has
   no new user input and invokes from the latest checkpoint state.
4. Append public AI text to the draft and flush in bounded time/size batches.
5. On `done`, flush and mark draft `complete`.
6. On browser cancellation, flush and mark draft `interrupted`; retain the
   checkpoint. On internal stream failure, flush safe text and mark draft
   `interrupted`/failed according to the public error policy.

The checkpointer recovers graph state after process loss. It does not continue
an aborted provider HTTP response at an exact token; Resume re-executes pending
graph work and writes a new assistant message.

## Transaction and Delete Boundaries

- Metadata/message inserts and draft updates use SQLAlchemy async sessions.
- Conversation deletion first proves ownership, then deletes application data
  and all saver rows for its thread. The service reports success only after both
  database responsibilities complete. The implementation documents its
  compensation/error behavior because application tables and saver operations
  are separate database APIs.
- A database/configuration failure produces the existing client-safe error
  envelope and is diagnosed only server-side.

## Configuration and Operations

- Add project-prefixed non-secret DB settings, including an async application
  URL and a PostgreSQL checkpointer URL. Real values live in `backend/.env`.
- Add Compose environment defaults and a named Postgres volume. No model secret
  appears in Compose files.
- First setup is explicit: start PostgreSQL, run `alembic upgrade head`, then
  run the documented checkpointer-setup command. FastAPI startup verifies
  configuration/lifecycle dependencies but does not change schemas.
- A documented destructive local reset is explicit, names only the compose
  project volume, and is never part of routine startup or test commands.

## Frontend State

`localStorage` retains only `local_owner_id` and `active_conversation_id`.
Conversation messages are fetched from the backend on selection/refresh; they
are no longer the source of truth in browser memory. A fresh browser creates an
owner ID and sees an empty list. The list provides New, switch, and a confirmed
permanent Delete. Interrupted messages offer Resume and display their status.

## Testing

- Database-free backend tests inject fake repositories/checkpoint graph seams
  for route ownership, service state transitions, draft flushing, safe errors,
  and stream cancellation.
- `pytest -m integration` uses Docker PostgreSQL and validates Alembic schema,
  checkpointer setup, owner isolation, restart/resume, and checkpoint/message
  deletion.
- Frontend Vitest tests local owner creation/persistence, list selection,
  refresh restoration, permanent-delete confirmation, fetching history,
  streaming persistence UI state, and Resume.

## Risks and Rollback

- Checkpoint resume behavior depends on graph cancellation timing; an integration
  test must prove the concrete pending-work path before UX claims are finalized.
- The API request shape changes from stateless history to conversation-scoped
  turns. Backend and frontend are changed together behind `/api/v1`.
- The module is additive: rollback removes Compose/database configuration and
  uses the prior stateless chat path only in a deliberate compatibility change;
  no automatic downgrade is promised once persisted data exists.
