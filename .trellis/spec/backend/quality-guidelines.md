# Quality Guidelines

## Required Patterns

- Target Python 3.12. Use `snake_case` for modules/functions/variables,
  `PascalCase` for classes/Pydantic models, and `UPPER_SNAKE_CASE` for constants.
- Public functions and cross-layer interfaces have explicit types.
- Use Pydantic schemas as runtime authority at the API boundary.
- Load `backend/.env` through `Settings` with the mandatory `TEMPLATE_` prefix.
  Real `.env` files, logs, virtual environments, and generated artifacts stay
  untracked.
- Keep provider construction lazy and injectable; tests use fakes/mocks.
- The graph is `START -> model -> tools? -> model -> END`, has recursion limit
  `12`, and only exposes AI text to public chat tokens.

## Forbidden Patterns

- Do not use unprefixed `OPENAI_*` or `APP_LOG_*` configuration: a system-level
  `OPENAI_API_KEY` can unexpectedly override the project setup.
- Do not put provider calls, graph wiring, tool execution, or secret handling
  in a FastAPI route.
- Do not expose exception details or tool output through public errors/tokens.
- Do not add shell, arbitrary filesystem, external-network, or write-capable
  tools without a separately reviewed capability boundary.

## Testing Requirements

Run all checks before a backend commit:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest
```

New schemas need validation tests; new routes need HTTP-boundary tests; service
or graph changes need fake-stream/model tests. No test may need a live key or
provider call.

## Code Review Checklist

- Does the change preserve `/api/v1` and the `{code,message}` error contract?
- Are stream events typed, safe, and terminal semantics tested?
- Is configuration scoped with `TEMPLATE_` and secrets absent from source/logs?
- Does the code belong in its boundary and preserve cancellation?
