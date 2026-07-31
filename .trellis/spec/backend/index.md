# Backend Development Guidelines

## Current Scope

The backend is a Python 3.12 `uv` project providing versioned FastAPI APIs,
authenticated PostgreSQL conversations, rotating device sessions, and LangGraph
durable checkpoints. It owns provider/auth credentials, graph construction,
request validation, safe errors, schema lifecycle and server logging. The
browser must never receive provider/database credentials, access/refresh token
values, server-owned `thread_id`, or LangGraph implementation details.

## Guidelines Index

| Guide | Description | Status |
|---|---|---|
| [Directory Structure](./directory-structure.md) | Application boundaries and module placement | Active |
| [Database Guidelines](./database-guidelines.md) | PostgreSQL schema, ownership, and checkpoint lifecycle | Active |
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
# Requires explicitly bootstrapped Docker PostgreSQL.
uv run pytest -o addopts="" -m integration
```

Read the referenced guideline before modifying its layer. All documentation in
this directory is English so it can be used directly as implementation context.
