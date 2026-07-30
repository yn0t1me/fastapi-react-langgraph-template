# PostgreSQL persistence and LangGraph checkpoints

## Goal

Add a PostgreSQL-backed persistence module to the reusable FastAPI + React +
LangGraph template. Conversations and messages must survive browser refreshes,
and LangGraph must persist durable checkpoints so an interrupted graph execution
can resume with the same thread state.

## Confirmed Facts

- The existing application is a stateless Vite SPA and FastAPI API. Chat uses
  `POST /api/v1/chat/stream` with `token`, `error`, and `done` SSE events.
- The frontend currently keeps history only in `useChat`; refresh clears it.
- The backend has no database, repository layer, migration tooling, or
  checkpointer. Its graph is compiled per request without a checkpointer.
- The user wants backend/frontend services started directly in host terminals.
  Database infrastructure should be Docker-managed.
- The user requires resumable LangGraph execution, not only persisted chat
  transcripts.
- Authentication and multi-tenancy are not part of the existing template.

## Requirements

- Add Docker Compose PostgreSQL development infrastructure without containerizing
  the FastAPI or Vite applications.
- Add database configuration, models, migrations, and tests suitable for local
  development and future extension.
- Persist conversation metadata and visible user/assistant messages.
- Bind every graph invocation to a stable LangGraph `thread_id` and configure a
  PostgreSQL checkpointer so interrupted execution can resume.
- Evolve the API and browser state without exposing Provider credentials or
  changing the public safety properties of the existing SSE stream.
- Document first-run database setup, migration, start, test, backup/reset
  boundaries, and all new non-secret environment settings.

## Out of Scope

- No authentication, user accounts, or production authorization. The local owner
  ID is only a development isolation boundary.
- No production deployment, managed PostgreSQL, CI/CD, or external observability
  integration.
- No arbitrary-write tools or changes that expose model credentials to the
  browser.

## Confirmed Interaction Model

- The first persistence UI includes a local conversation list with explicit
  New, switch, and delete actions. The browser retains the selected
  conversation ID so a refresh can restore it when it still exists.
- Each conversation maps to one stable LangGraph `thread_id`. Switching a
  conversation switches both the visible messages and checkpoint namespace, so
  graph state cannot bleed between conversations.

## Confirmed Local Ownership Model

- Each browser creates and persists a random opaque local owner ID. It sends
  that value with every conversation list/read/delete/chat request.
- The backend stores the ID as `owner_id` and scopes every conversation lookup
  and mutation to it. A supplied conversation ID alone is never sufficient to
  read, stream to, or delete a conversation.
- This is development isolation, not authentication or an authorization
  security boundary. A later authentication adapter replaces local owner-ID
  resolution with a real user ID while preserving the ownership-scoped API and
  database queries.

## Confirmed Stop Behavior

- If the browser stops an active stream, retain the user turn and all received
  assistant text. Persist that assistant row with `status="interrupted"` rather
  than representing it as complete.
- Retain the conversation's LangGraph checkpoint. Reloading the conversation
  displays the partial answer and its interrupted state.

## Confirmed Resume Behavior

- An `interrupted` assistant message exposes an explicit Resume action. It
  resumes graph work for the same conversation and stable `thread_id` from the
  latest durable LangGraph checkpoint.
- Resume streams a new assistant response and persists it as a new message;
  the original interrupted row remains immutable history. The implementation
  must not claim that a provider's already-aborted token stream resumes from
  its exact last token.
- A backend restart must preserve the same checkpoint-backed resume behavior.

## Confirmed Deletion Policy

- Delete is permanent in v1. An ownership-scoped delete removes the
  conversation, every visible message, and all LangGraph checkpoint data for
  its stable `thread_id`; no restore window or soft-delete state exists.
- The UI must make the permanent consequence clear before issuing the request.

## Confirmed Test Strategy

- The ordinary backend test suite remains fast and database-free, using fakes
  for repository and checkpoint-facing behavior.
- A separately documented PostgreSQL integration-test command starts the Docker
  database and runs tests marked `integration`. It verifies real migrations,
  transactions, owner isolation, persisted messages, durable checkpoints,
  restart/resume behavior, and permanent deletion.

## Confirmed Migration Lifecycle

- Developers explicitly start PostgreSQL and run `alembic upgrade head` before
  starting FastAPI. The application never applies migrations automatically at
  startup.
- A failed or unapplied migration remains an operator-visible setup issue; it
  is not silently hidden by application startup behavior.

## Confirmed Conversation Labels

- A newly created conversation displays `New conversation`. Once its first
  user message is persisted, its title becomes the normalized first 60
  characters of that message. v1 has no manual rename API or UI.

## Confirmed Streaming Persistence

- The backend persists the user message immediately, then creates one
  `assistant / streaming` draft row before consuming model output.
- It flushes received assistant text in bounded batches during generation rather
  than issuing a database transaction for every token. Normal completion marks
  the row complete; user Stop marks it interrupted.
- If the backend fails, persisted text through the last flush remains visible;
  the maximum unpersisted tail is the current flush window. The stable
  checkpoint remains available for Resume.

## API Compatibility Decision

- The existing stateless chat request that submits a complete browser history is
  replaced by a conversation-scoped request containing `conversation_id`, the
  local owner ID, and one new user content value. The persisted graph thread is
  the conversation source of execution state; resubmitting complete history
  would duplicate messages in LangGraph's reducer.
- The versioned API keeps the `/api/v1` prefix and the public `token`, `error`,
  and `done` SSE event contract. Conversation CRUD and Resume endpoints are
  added under the same prefix.

## Acceptance Criteria

- [ ] `docker compose up -d postgres` starts only PostgreSQL; FastAPI and Vite
  continue to run directly from their respective host terminals.
- [ ] A developer can explicitly run Alembic migrations and checkpointer setup
  from documented commands. Neither operation runs automatically at API startup.
- [ ] A fresh browser gets a persisted local owner ID and sees only its own
  conversations. A conversation ID supplied with a different owner ID returns
  the safe not-found behavior for read, chat, resume, and delete.
- [ ] The UI supports New, selecting a conversation, reloading persisted history,
  and confirmed permanent Delete. A new conversation title becomes the first 60
  normalized characters of its first user message.
- [ ] A new chat turn persists the user message and a streaming assistant draft;
  normal completion produces `complete`, and Stop preserves received text as
  `interrupted`.
- [ ] Refreshing a conversation shows persisted messages, including partial
  interrupted text, without requiring a model API key for read/list operations.
- [ ] Resume is available for an interrupted message, uses the conversation's
  stored thread ID and latest durable checkpoint, produces a new assistant row,
  and leaves the original interrupted row unchanged.
- [ ] A backend restart does not destroy checkpoint-backed Resume capability.
- [ ] Permanent Delete removes owner-scoped application data and all LangGraph
  checkpoint data for that conversation thread.
- [ ] Existing public SSE `token`, `error`, and `done` shapes stay client-safe;
  the browser never receives database or provider credentials.
- [ ] Ordinary backend tests run without Docker PostgreSQL. Marked integration
  tests verify actual migration, checkpoint, isolation, restart/resume, and
  permanent deletion behavior against Compose PostgreSQL.
- [ ] Backend and frontend formatting, linting, typing, tests, and production
  build all pass; documentation and `.env.example` cover configuration,
  migrations, checkpointer setup, integration tests, and safe local reset.
