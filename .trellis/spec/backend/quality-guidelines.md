# Quality Guidelines

## Required Patterns

- Target Python 3.12. Use `snake_case` for modules/functions/variables,
  `PascalCase` for classes/Pydantic models, and `UPPER_SNAKE_CASE` for constants.
- Public functions and cross-layer interfaces have explicit types; Pydantic
  schemas are runtime authority at HTTP boundaries.
- Load `backend/.env` only through `Settings` and mandatory `TEMPLATE_` prefix.
  `.env`, logs, virtual environments, database dumps/volumes and generated
  artifacts remain untracked.
- Keep provider construction lazy/injectable. Keep checkpoints injectable and
  build `thread_config` only from the owner-scoped stored `Conversation`.
- Persist a streaming draft before graph output; finalize it in all normal,
  error, cancellation and generator-close paths.
- `AsyncPostgresSaver.setup()` is explicit bootstrap only; FastAPI startup must
  never migrate either application or checkpoint schema.
- Langfuse is optional best-effort observability: production always redacts
  callback content; development content capture is explicit; a deployment HMAC
  pseudonymizes the user dimension; SDK/export failure cannot affect streams.
- Authentication uses Argon2id hashes, a 15-minute signed access JWT in an
  HttpOnly cookie, and opaque rotating refresh tokens stored only as digests.
  Production startup fails if JWT secret/origin/Secure-cookie configuration is
  unsafe; unsafe authenticated requests require double-submit CSRF.

## Forbidden Patterns

- Do not use unprefixed `OPENAI_*`/`APP_LOG_*`: a system `OPENAI_API_KEY` can
  override intended project configuration.
- Do not use a process-global list/dict as session persistence, accept a
  browser owner ID, take a request-controlled checkpoint thread ID, or expose
  token/password/digest values to logs/responses.
- Do not put provider calls, graph wiring, SQL queries, schema setup, tool
  execution or secret handling in a FastAPI route.
- Do not expose exception details/tool output through public errors/tokens, or
  claim Resume exactly continues an aborted provider token response.
- Do not replace checkpoint `thread_config` or `recursion_limit` when merging
  observability callbacks, trace the legacy stateless stream, or send email/raw
  UUID/authentication values to Langfuse.

## Testing Requirements

Run before a backend commit:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest
uv run pytest -o addopts="" -m integration
```

New schemas/routes need validation and HTTP-boundary tests; lifecycle changes
need fake-stream/repository tests. Real PostgreSQL behavior is marker
`integration`; ordinary tests must not need Docker, a key or a Provider call.

## Code Review Checklist

- Is every conversation operation verified-user-scoped and is `thread_id`
  server-owned?
- Are access/refresh cookies, CSRF, trusted Origin, rotation and replay-family
  revocation handled at their documented boundaries?
- Are migration/checkpointer setup commands explicit and separate?
- Do terminal SSE behavior and persisted draft status agree on success, error,
  Stop and disconnect?
- Are `TEMPLATE_` configuration/secrets absent from browser, source and logs?
- Does every durable trace keep HMAC user/session/correlation boundaries and
  preserve chat/Resume success, error, Stop and disconnect semantics when the
  exporter is disabled or failing?
