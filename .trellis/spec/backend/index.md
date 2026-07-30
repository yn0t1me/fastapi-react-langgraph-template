# Backend Development Guidelines

## Current Scope

The backend is a Python 3.12 `uv` project providing a versioned FastAPI API
and a stateless LangGraph chat example. It owns provider credentials, graph
construction, request validation, safe errors, and server logging. The browser
must never receive provider credentials or LangGraph implementation details.

## Guidelines Index

| Guide | Description | Status |
|---|---|---|
| [Directory Structure](./directory-structure.md) | Application boundaries and module placement | Active |
| [Database Guidelines](./database-guidelines.md) | Deliberate no-database boundary for v1 | Active |
| [Error Handling](./error-handling.md) | JSON and SSE safe-error contract | Active |
| [Quality Guidelines](./quality-guidelines.md) | Python conventions and checks | Active |
| [Logging Guidelines](./logging-guidelines.md) | Stdlib logging and secret-safe policy | Active |

## Required Checks

```bash
cd backend
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest
```

Read the referenced guideline before modifying its layer. All documentation in
this directory is English so it can be used directly as implementation context.
