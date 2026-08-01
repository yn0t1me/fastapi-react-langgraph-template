# Implementation Plan: LangGraph Execution Observability

## Preconditions

- Confirm the Langfuse Cloud project exists and provide only local/deployment
  configuration after code is complete; keys must not be committed.
- Read backend directory, logging, error-handling, database and quality specs
  before implementation.
- Verify the selected `langfuse` SDK's current LangChain/LangGraph callback API
  against its official documentation before choosing imports/call signatures.

## Ordered Work

1. Add and lock the Langfuse Python SDK in `backend/pyproject.toml` / `uv.lock`.
2. Extend `Settings`, `.env.example`, configuration tests, and production
   validation so Langfuse is optional, settings are secret-safe, production
   forces content capture off, and incomplete settings result in a no-op.
3. Implement the central observability adapter in `app/core/`:
   - safe SDK creation and one-time degraded-mode diagnostics;
   - deterministic HMAC user pseudonymization;
   - correlation-ID/root-trace and callback/config creation;
   - best-effort completion/flush without surfacing SDK errors.
4. Wire the adapter through app state, the conversation service dependency and
   only `stream_new_turn` / `stream_resume` into `_stream_draft`.
5. Merge the callback into the existing graph config without replacing
   `thread_config` or `recursion_limit`; add root lifecycle completion for
   success, provider configuration, general failure, cancellation and closed
   SSE generator paths.
6. Add safe application lifecycle/error logs containing only the correlation
   ID, execution kind, outcome and timing/counts. Do not add conversation text,
   raw IDs, credentials or Cloud keys to logs.
7. Add focused unit/API/service tests using fakes, then update README/backend
   README and backend observability/logging specifications with configuration,
   Cloud data boundary, development capture and production force-off rules.
8. Run the full backend quality gate and manually verify a configured local
   development execution in Langfuse Cloud. Recheck that no untracked `.env`,
   key or captured-content fixture is staged.

## Validation Commands

```bash
cd backend
uv lock
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest
uv run pytest -o addopts="" -m integration
```

Manual Cloud verification (development only): configure a disposable Langfuse
project with `LANGFUSE_ENABLED=true` and `LANGFUSE_CAPTURE_CONTENT=true`, run a
new conversation turn and Resume, then confirm trace names, pseudonymous user
filtering, session/thread grouping, nested model/tool observations and content
visibility. Repeat with `APP_ENVIRONMENT=production` and capture requested:
confirm inputs/outputs are absent while safe trace structure remains.

## Risk and Rollback Gates

- Stop and correct the design if the SDK callback cannot suppress content while
  retaining the desired metadata; do not implement a partial policy that leaks
  production text.
- Stop if callback configuration overrides or loses LangGraph's checkpoint
  `thread_id` config; checkpoint continuity is a hard compatibility contract.
- Treat an SDK exception escaping to a conversation stream as a release blocker.
- Roll back operationally by setting `TEMPLATE_LANGFUSE_ENABLED=false`; do not
  add database migrations or a runtime Cloud dependency to normal chat.
