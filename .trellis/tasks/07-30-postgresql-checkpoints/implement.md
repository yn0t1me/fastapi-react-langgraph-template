# Implementation Plan: PostgreSQL Persistence and LangGraph Checkpoints

## Preconditions

- Read the backend and frontend specifications plus this task's design before
  modifying code.
- Keep FastAPI/Vite host-run; only PostgreSQL belongs in Docker Compose.
- Do not commit `.env`, database volumes/dumps, or provider credentials.

## Ordered Review Gates

1. Add PostgreSQL Compose infrastructure, project-prefixed database settings,
   SQLAlchemy/Alembic dependencies, and explicit bootstrap documentation.
   - Verify Compose starts and application imports do not auto-migrate.
   - Stop for review and commit after approval.
2. Add application database engine/session boundary, conversation/message
   models, initial Alembic revision, owner-scoped repository contracts, and
   database-free unit tests.
   - Verify normal backend tests and explicit migration against Docker Postgres.
   - Stop for review and commit after approval.
3. Add `AsyncPostgresSaver` lifecycle, thread-bound graph factory, explicit
   checkpointer setup, durable deletion, and integration tests for restart and
   pending-work Resume behavior.
   - Confirm actual checkpointer behavior before exposing Resume UI/API.
   - Stop for review and commit after approval.
4. Add conversation CRUD/history APIs and migrate streaming API to
   conversation-scoped input with persisted user/draft/complete/interrupted
   transitions and bounded flushes.
   - Preserve safe SSE/error contracts and test cancellation/failure.
   - Stop for review and commit after approval.
5. Add frontend local owner/active-conversation persistence, conversation list,
   New/switch/delete confirmation, server-backed history, streaming draft UI,
   and Resume action.
   - Test refresh restoration, isolation header use, delete, and Resume.
   - Stop for review and commit after approval.
6. Update README, example environment files, Docker/Alembic/checkpointer
   commands, and both layer specifications. Run full unit, integration, and
   frontend quality checks; then stop for final review before final commit and
   task archival.

## Validation Commands

```bash
# Infrastructure and schema
docker compose up -d postgres
cd backend
uv sync --all-groups
uv run alembic upgrade head
uv run python -m app.db.setup_checkpointer

# Normal backend checks (no Docker required after unit-test fakes are in place)
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest

# PostgreSQL integration checks
uv run pytest -m integration

# Frontend checks
cd ../frontend
pnpm format:check
pnpm lint
pnpm typecheck
pnpm run test --run
pnpm build
```

## Risk Controls

- Verify every owner-scoped repository query and deletion receives both owner
  and conversation IDs.
- Do not set the graph's `thread_id` from request-controlled arbitrary values;
  fetch it from the owner-scoped conversation record.
- Do not duplicate complete browser history into a checkpoint-backed reducer.
- Never auto-run Alembic or saver setup during application startup.
- Treat a stopped provider request as a re-execution from durable graph state,
  not exact token continuation.
