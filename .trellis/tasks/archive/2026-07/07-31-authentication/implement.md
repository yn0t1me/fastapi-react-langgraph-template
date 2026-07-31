# Implementation Plan: Local Authentication and Device Sessions

## Preconditions

- Work only on `feature/authentication`, targeting `dev`.
- Read backend/frontend specs and this design before each affected layer.
- Preserve explicit Docker/PostgreSQL, Alembic and LangGraph bootstrap lifecycle.
- Do not commit `.env`, cookie/token values, database volumes/dumps or logs.

## Ordered Review Gates

1. Add security dependencies, project-prefixed auth settings and `.env.example`
   documentation; add pure password/JWT/refresh/CSRF/origin utilities with tests.
   - Verify secure production configuration and no secret logging.
   - Stop for review and commit after approval.
2. Add users/refresh-session ORM models and a single Alembic migration that
   replaces anonymous conversation ownership with a user foreign key; add
   repository interfaces and database-free tests.
   - Require explicit local reset before applying migration; do not implement
     anonymous-data claim/migration.
   - Stop for review and commit after approval.
3. Add auth services, routes/dependencies, cookie issuing/clearing, rotation,
   replay-family revocation, CSRF and Origin checks, and authenticated migration
   of conversation routes. Add API/service tests and PostgreSQL integration
   coverage for rotation/replay.
   - Preserve safe JSON/SSE errors and foreign-conversation 404 behavior.
   - Stop for review and commit after approval.
4. Add frontend auth API/provider/forms/bootstrap, single-flight refresh,
   authenticated chat transport, logout and Account/device-management UI.
   - Remove local owner storage/header and retain only active conversation ID.
   - Stop for review and commit after approval.
5. Update README, `.env.example`, backend/frontend specifications and task
   records. Run complete backend/unit/integration and frontend quality suites;
   stop for final review before documentation commit and archival.

## Validation Commands

```bash
# PostgreSQL first, then explicit schema/checkpoint lifecycle
docker compose up -d postgres
cd backend
uv sync --all-groups
uv run alembic upgrade head
uv run python -m app.db.checkpoint_setup
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest
uv run pytest -o addopts="" -m integration

cd ../frontend
pnpm format:check
pnpm lint
pnpm typecheck
pnpm run test --run
pnpm build
```

## Risk Controls

- The user ID and family ID derive only from verified access JWT claims; never
  accept either as an arbitrary request owner/session selector.
- Rotation must be transactional / concurrency-safe so only one refresh can
  consume an active token; every later use becomes family revocation.
- Constant-time compare CSRF token/cookie values; exact cookie clear paths must
  match set paths.
- Keep refresh session/token hash values, passwords, cookie headers and JWT
  claims out of logs/errors/browser storage.
- Maintain single-flight frontend refresh to avoid accidental family revocation
  from concurrent requests using one refresh token.
