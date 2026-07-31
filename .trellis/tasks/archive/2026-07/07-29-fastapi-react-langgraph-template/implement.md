# Implementation Plan: FastAPI React LangGraph Template

## Preconditions

- Review backend and frontend Trellis specifications before creating source in
  either layer.
- Confirm available Python/Node tooling and choose dependency versions that
  install successfully in the local environment.
- Keep real credentials out of terminal captures, source files, and tests.

## Completed Work

1. [x] Add root repository hygiene and documentation skeleton.
   - Add `.gitignore` entries for real environment files and generated output.
   - Add root README architecture, prerequisites, setup, run, test, and future
     persistence extension guidance.
2. [x] Scaffold the `backend/` uv project.
   - Define FastAPI, LangGraph/OpenAI-compatible integration, settings,
     streaming, and test dependencies in `pyproject.toml`.
   - Generate and commit `uv.lock`.
   - Add `backend/.env.example` and typed settings that load `backend/.env`.
   - Configure standard-library terminal logging and an `.env`-controlled,
     size-based rotating file handler; ignore local log output.
   - Configure Python 3.12, Ruff, mypy, Pytest, and HTTPX with documented
     scripts or equivalent `uv run` commands.
3. [x] Implement backend contracts and graph.
   - Add `GET /api/v1/health` and `POST /api/v1/chat/stream` with validated
     typed chat-history input.
   - Build the safe tool-enabled LangGraph agent loop behind a service adapter.
   - Translate graph/model output into documented `token`, `error`, and `done`
     SSE frames; handle client disconnect/cancellation without leaking errors.
4. [x] Add backend tests.
   - Test request validation, health behavior, stream framing, graph routing,
     safe stream failure, and cancellation where feasible.
   - Mock provider-facing behavior; no live key or network is required.
5. [x] Scaffold the `frontend/` Vite React TypeScript pnpm project.
   - Declare and lock the pnpm version; generate and commit `pnpm-lock.yaml`.
   - Configure development API access through a Vite proxy or documented local
     API URL setting without exposing provider settings.
   - Configure TypeScript strict mode, Tailwind CSS, ESLint, Prettier, Vitest,
     and React Testing Library with documented pnpm scripts.
6. [x] Implement the chat UI and stream client.
   - Keep multi-message state in React memory.
   - Submit the full history to the streaming endpoint using `fetch`.
   - Parse SSE incrementally; update a pending assistant message for tokens.
   - Add send lockout, loading status, Stop via `AbortController`, and clear
     errors for HTTP/SSE failures.
7. [x] Add frontend tests and polish the user-facing template.
   - Test stream parsing and critical chat-state transitions with mocked fetch.
   - Ensure keyboard/accessibility basics, responsive readable layout, and
     useful empty/loading/error states.
8. [x] Verify the complete template and documentation.
   - Run formatter, lint, type checks, and tests in both applications.
   - Build the frontend and verify backend import/startup checks.
   - Manually run the two host processes with a local `.env` and validate a
     streaming multi-turn conversation plus the safe tool path.

## Final Validation Results

The final checks completed successfully:

```bash
cd backend
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest                 # 42 passed

cd ../frontend
pnpm install --frozen-lockfile --offline
pnpm format:check
pnpm lint
pnpm typecheck
pnpm run test --run           # 11 passed
pnpm build
```

## Review Gates

- Before source edits: load applicable Trellis backend/frontend specifications.
- Before marking implementation ready: run the project quality-check workflow
  across both applications and verify data flow from UI history to SSE to graph.
- Before commit: confirm no `.env`, credential, generated virtualenv, or Node
  module files are staged.

## Risk Points and Rollback

- SSE event shape is a cross-layer contract; backend and frontend changes must
  be reviewed together.
- OpenAI-compatible providers differ in tool-call/stream behavior. Keep the
  model adapter isolated and test it using mocked stream events.
- The first milestone has no persistence. Do not accidentally introduce an
  in-memory global conversation store that would imply server session state.
- If a streaming detail blocks progress, adjust the isolated stream adapter;
  do not replace the planned graph or client history contract with a duplicate
  non-streaming API.
