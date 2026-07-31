# Quality Guidelines

## Required Patterns

- TypeScript strict mode is mandatory. Do not use `any` or unchecked assertions
  at API boundaries.
- Use `pnpm` through the committed lockfile and package-manager metadata.
- Components remain presentational; API streaming belongs in `api/` and state
  transitions belong in hooks.
- Use Tailwind plus `cn` for conditional utilities; no component-library
  dependency is part of this template baseline.
- Frontend code never receives or reads model credentials. `VITE_*` values are
  public and may configure only browser-safe values such as API base URLs.
- `localStorage` may contain only the validated active conversation UUID.
  Access/refresh tokens stay in HttpOnly cookies; CSRF is a separate readable,
  non-identity cookie copied only to unsafe request headers.

## Forbidden Patterns

- Do not use `EventSource` for this endpoint: it is GET-only while chat is a
  POST request. Use `fetch` and `ReadableStream`.
- Do not assume `ReadableStream` chunks correspond to SSE event frames.
- Do not create an untested duplicate non-streaming endpoint/client path.
- Do not resend complete browser history to conversation streaming endpoints;
  send one `{content}` input because the backend checkpoint owns graph state.
- Do not surface Resume for a non-final/non-interrupted message or imply exact
  continuation of a provider request that was already aborted.
- Do not send `X-Local-Owner-Id`, put tokens in storage, or bypass the shared
  authenticated transport for Account/chat protected requests.
- Do not use `pnpm test --run`; use `pnpm run test --run`.

## Testing Requirements

Run before a frontend commit:

```bash
pnpm format:check
pnpm lint
pnpm typecheck
pnpm run test --run
pnpm build
```

Use Vitest and React Testing Library with mocked fetch/streams. Test behavior,
not implementation details, and never require a backend, API key, or browser
E2E runner.

## Code Review Checklist

- Does the change preserve credentials/CSRF transport, typed conversation
  POST/SSE contract and safe errors?
- Are streaming/cancellation and duplicate-send state transitions covered?
- Are provider/database secrets absent from source, storage, `.env` examples,
  and Vite variables?
- Is feature ownership clear and shared code genuinely reusable?
