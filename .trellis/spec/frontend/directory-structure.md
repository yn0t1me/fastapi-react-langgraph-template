# Directory Structure

## Scope / Trigger

Chat behavior has a client API boundary, stateful logic, and presentation.
Feature-first placement prevents `App.tsx` becoming a second API client or
unrelated features importing chat internals.

## Directory Layout

```text
frontend/src/
  app/                  # composition root and app-level tests
  features/chat/
    api/                # owner storage, conversation fetch and SSE parser
    components/         # chat-specific presentation
    hooks/              # chat state and orchestration
    types.ts            # feature-local API and UI types
  shared/
    lib/                # reusable utilities, e.g. cn
    styles/             # application Tailwind CSS
  test/                 # test setup
```

## Contracts

- Keep code owned only by chat in `features/chat`; promote code to `shared/`
  only after it is genuinely reusable.
- `app/App.tsx` composes the feature; it does not parse SSE or implement
  request state.
- API route literals and `X-Local-Owner-Id` transport live in the API module,
  not components. The client always calls relative `/api/...`; Vite owns the
  local proxy configuration.
- `api/localOwner.ts` is the only owner-ID localStorage boundary. It stores
  UUID-shaped `local_owner_id` and active conversation ID only; no messages,
  Provider settings or credentials belong there.
- Tests live alongside their source boundary using `*.test.ts` or `*.test.tsx`.

## Naming

Use `PascalCase.tsx` for components, `camelCase.ts` for modules, and `useX.ts`
for hooks. Components, props, and exported type aliases use `PascalCase`;
values/functions use `camelCase`.

## Wrong vs Correct

```tsx
// Wrong: route and stream mechanics inside a button component.
fetch('/api/v1/conversations/id/chat/stream', { body: JSON.stringify({ content }) });

// Correct: UI calls the feature hook; the API module owns transport.
const { send } = useChat();
```
