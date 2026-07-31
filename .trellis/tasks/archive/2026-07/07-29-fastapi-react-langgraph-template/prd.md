# FastAPI React LangGraph Template

## Goal

Build a personal, reusable FastAPI + React template with LangGraph integration.
The first milestone should provide a runnable end-to-end AI workflow rather
than only disconnected framework scaffolding.

## Confirmed Facts

- The workspace currently contains Trellis project infrastructure but no
  application source code, package manifests, or deployment configuration.
- The project has dedicated `backend` and `frontend` specification layers.
- This is a new, independent task; the existing bootstrap-guidelines task
  remains responsible only for project guidelines.

## Requirements

- Provide a clear repository structure for a FastAPI backend and React
  frontend that can be reused as a personal starter template.
- Integrate LangGraph behind a backend API boundary, so the browser never
  needs direct provider credentials or LangGraph internals.
- Include one meaningful end-to-end workflow that demonstrates sending user
  input from React, running a LangGraph graph in FastAPI, and rendering the
  result in the UI.
- Keep secrets and environment-specific settings out of source control and
  document the required local configuration.
- Provide repeatable local development startup and validation instructions.

## Proposed First-Milestone Scope

- FastAPI service with health endpoint and typed API contract for the example
  LangGraph workflow.
- Vite + React + TypeScript single-page application with a focused chat or
  workflow test screen.
- A minimal LangGraph graph with explicit state and an OpenAI API-backed model
  configuration by default.
- A streaming chat endpoint using Server-Sent Events (SSE), with the React UI
  rendering model content incrementally as it arrives.
- Client behavior for a request in progress: prevent duplicate submissions,
  show generation state, and allow the user to stop the stream.
- A multi-message chat experience: the React app keeps the current
  conversation in browser memory and submits the complete message history for
  each turn; refreshing the browser clears that history.
- A LangGraph agent loop that can conditionally invoke a small, safe local
  demonstration tool and then return to the model. The tool must have no
  external side effects or arbitrary filesystem, shell, or network access.
- A persistent local environment-file workflow: the backend automatically
  loads its `.env` file during startup, while version control contains only a
  documented `.env.example` template.
- Frontend-to-backend error handling suitable for local development.
- Root documentation, example environment files, and commands for running the
  two applications directly on the host for an observable debugging workflow.
- A `uv`-managed Python project with `pyproject.toml` and a committed lockfile
  for reproducible backend dependency installation.
- A `pnpm`-managed frontend project with a committed lockfile and documented
  Corepack setup for reproducible Node.js package-manager usage.
- Tailwind CSS for the frontend styling system. Repeated visual patterns are
  encapsulated in semantic React components and conditional utility classes
  use a shared class-merging helper.
- Manually maintained frontend TypeScript API types, kept next to the chat
  feature. Backend Pydantic schemas remain the runtime contract authority;
  any contract change updates both representations and their tests.
- A feature-oriented source layout: FastAPI separates `api`, `schemas`,
  `services`, `graphs`, `tools`, and `core`; React owns chat code under
  `src/features/chat`, with only reusable code in `src/shared`.
- A first-milestone test baseline of backend unit/API-boundary tests and
  frontend unit/component tests. Tests use mocks for provider and stream
  behavior; browser end-to-end tooling is deliberately deferred.
- A stable, client-safe error contract with `code` and `message` fields for
  both ordinary JSON HTTP errors and SSE `error` events after a stream begins.
- Standard-library Python `logging` configured for readable terminal output by
  default and optional size-based rotating local files. The first milestone
  installs no third-party LLM observability integration.
- Versioned HTTP API paths: `GET /api/v1/health` and
  `POST /api/v1/chat/stream`. The frontend reads the API base URL from one
  configuration point and never duplicates route literals across components.
- A consistent quality toolchain: Python 3.12 with Ruff, mypy, Pytest, and
  HTTPX; TypeScript strict mode with ESLint, Prettier, Vitest, and React
  Testing Library.
- Docker Compose support for optional infrastructure services introduced by
  future template modules (for example, a database), without making the
  backend and frontend containers mandatory for daily development.

## Acceptance Criteria

- [x] A new developer can configure environment variables from documented
  examples and start the backend and frontend locally.
- [x] Backend installation and commands are reproducible with `uv sync` and
  `uv run`, without requiring a manually activated virtual environment.
- [x] Frontend installation and commands use `pnpm`, with its version and
  lockfile represented in the repository rather than relying on a global
  package-manager version.
- [x] The chat UI uses Tailwind CSS without a separate component-library
  dependency, and it does not duplicate long conditional class lists across
  components.
- [x] The chat request, message, and SSE event shapes are represented in both
  backend Pydantic schemas and frontend feature types, with tests updated when
  either contract changes.
- [x] New source follows the agreed backend layering and frontend feature
  layout; persistence directories are not created until a real persistence
  module is added.
- [x] Automated tests do not require a real API key, external provider call,
  or browser end-to-end test runner.
- [x] Validation and pre-stream failures return a JSON `{ code, message }`
  error; failures after a stream starts emit the same payload through an SSE
  `error` event, without exposing provider internals or secrets.
- [x] Application logs are visible in the manually started backend terminal;
  an explicitly configured local rotating-file handler works without recording
  secrets or full conversation content, and its output directory is ignored by
  Git.
- [x] The documented health and streaming endpoints use the `/api/v1` prefix,
  and the frontend makes its streaming request through a centralized API URL
  configuration.
- [x] The documented backend and frontend quality commands run successfully
  and enforce formatting, linting, static typing, tests, and a frontend
  production build without live provider access.
- [x] The frontend can call the FastAPI service and visibly render a response
  from the example LangGraph workflow incrementally rather than waiting for a
  complete answer.
- [x] The UI prevents duplicate sends during generation and lets the user stop
  an active stream without leaving its already received content unusable.
- [x] A follow-up message receives the previous in-page messages as context,
  while a browser refresh starts a new empty conversation.
- [x] The example graph demonstrates model-to-tool conditional routing and a
  tool result flowing back to the model, using only a safe built-in tool.
- [x] The backend exposes a health check and rejects malformed workflow input
  with a clear client-safe response.
- [x] Provider credentials remain server-side and no real secret is committed.
- [x] A developer can copy the documented `.env.example` file, set provider
  values once, and start the backend without injecting environment variables
  on every command invocation.
- [x] Automated checks cover the backend workflow/API boundary and the
  frontend API interaction or presentation path, proportionate to the chosen
  stack.
- [x] The README explains the architecture, setup, development commands, and
  the intended extension points for future graphs.
- [x] The recommended development commands keep backend and frontend logs in
  the developer's terminals, while infrastructure services can be started and
  observed through Docker Compose.

## Out Of Scope for the First Milestone

- Production authentication, authorization, user accounts, or multi-tenancy.
- Database persistence, long-term memory, and durable LangGraph checkpoints.
- Production deployment, CI/CD, observability platform integrations, and
  advanced rate limiting.
- A multi-agent tool ecosystem, retrieval pipeline, or visual graph editor.
- Tools with arbitrary shell, filesystem, external-network, or write access.

## Final Decisions

- The default graph uses an OpenAI-compatible API. Configuration supports a
  configurable API base URL and model name so compatible services can replace
  the default without an application-code change.
- Real `.env` files are ignored by Git; `.env.example` documents every
  required and optional setting without containing secrets.
- The primary chat API uses an SSE response and the client must consume it
  incrementally. A non-streaming duplicate endpoint is not required.
- Recommended development workflow: run the FastAPI and React services
  directly on the host to retain terminal output, debuggers, and fast reload;
  use Docker Compose only for infrastructure dependencies. A fully
  containerized application path may be added later as a convenience.
- The first milestone is deliberately stateless: requests and chat display
  state remain in process/browser memory only. PostgreSQL persistence and a
  durable LangGraph checkpoint module are planned follow-up capabilities, not
  initial requirements.
- The frontend baseline is Vite + React + TypeScript. It is an independently
  served SPA; FastAPI remains the sole application backend and provider-key
  boundary.
- The example UI is a multi-message chat. It sends browser-memory history on
  every turn and deliberately discards it on refresh; no persistent session ID
  or LangGraph checkpointer is required in the first milestone.
- The backend uses `uv` as the standard Python dependency and environment
  manager. The committed `uv.lock` is the authoritative resolved dependency
  set.
- The frontend uses `pnpm`. The repository commits `pnpm-lock.yaml` and uses
  Corepack/package metadata to guide a consistent pnpm version.
- The frontend uses Tailwind CSS. `clsx` and `tailwind-merge` provide the
  shared `cn` utility for conditional utility classes. The first milestone
  does not add a component library; semantic components own repeated UI
  patterns.
- API types are hand-maintained in the first milestone. Pydantic schemas are
  the backend runtime authority; matching frontend types are co-located with
  the consuming feature. OpenAPI client generation is deferred until the API
  surface makes its tooling cost worthwhile.
- The approved layout is `backend/app/{api,schemas,services,graphs,tools,core}`
  and `frontend/src/{app,features/chat,shared}`. Tests parallel their relevant
  source layers/features. Future `db`, `repositories`, and migration paths are
  added only with the persistence module.
- The first milestone uses Pytest/HTTPX backend unit and API-boundary tests,
  plus Vitest/React Testing Library frontend unit and component tests. Browser
  end-to-end testing is deferred; all initial checks must use mocked model and
  stream behavior rather than live credentials or providers.
- The public error envelope is `{ code, message }`. Validation, route, and
  pre-stream configuration failures return JSON HTTP errors; a failure after
  stream headers are committed becomes a same-shape SSE `error` event.
  Server-side diagnostic details never enter client responses or event data.
- Backend logging uses the Python standard-library `logging` module. It emits
  readable lifecycle metadata to the terminal by default and can add a
  size-based `RotatingFileHandler` only when enabled by `.env` settings. Logs
  omit keys, authorization data, full request bodies, full messages, and full
  model output. Message previews are opt-in, bounded, and disabled by default.
- Langfuse is the preferred future LLM-observability option due to its
  framework independence and self-hosting path. It is intentionally absent
  from the first milestone; no model trace leaves the local application.
- All public HTTP routes begin with `/api/v1`. The initial endpoints are
  `GET /api/v1/health` and `POST /api/v1/chat/stream`; the frontend consumes
  them through one configuration/API-client boundary.
- The quality toolchain is Python 3.12 + Ruff (format and lint) + mypy +
  Pytest/HTTPX, and TypeScript strict mode + ESLint + Prettier + Vitest + React
  Testing Library. Repository scripts expose the documented checks; all checks
  must run without live provider access.
- Backend logs lifecycle/error metadata only. Full request bodies, messages,
  model output, credentials, and authorization values are never logged.
  `TEMPLATE_APP_LOG_MESSAGE_PREVIEWS` remains disabled and reserved for a
  future bounded opt-in policy.
- The example graph is an agent loop: model -> conditional tool node -> model
  -> end. Its single demonstration tool is local, deterministic, read-only,
  and explicitly limited in scope.
- The source layout, code-quality toolchain, test layout, import conventions,
  styling approach, and API type-sharing strategy are captured in the active
  Trellis backend/frontend specifications.

## Completion Evidence

- Browser verification confirmed incremental token rendering with a configured
  GLM OpenAI-compatible provider.
- Backend final check: Ruff format/lint, mypy, and Pytest all passed; Pytest
  reported `42 passed`.
- Frontend final check: frozen offline pnpm install, Prettier, ESLint,
  TypeScript, Vitest (`11 passed`), and production build all passed.
- Repository integrity check confirmed `.env`, `.venv`, `node_modules`,
  frontend `dist`, and local logs are ignored and not tracked.

## Notes

- This is a complex task. Add `design.md` and `implement.md` after the
  remaining product decisions are resolved, before task activation.
