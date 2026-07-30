# State Management

## Current Contract

Chat state is React hook state in browser memory. It contains client message
IDs, display status, current stream status, and a safe error. Refreshing the
page intentionally clears all of it.

## State Categories

- Feature-local: `messages`, `status`, `error`, and the active controller in
  `useChat`.
- Request payload: only `{role, content}` from completed messages.
- Server state: none in v1. The backend does not retain a conversation or
  expose a session ID.
- Global store: none. Do not add one for a single chat feature without a
  concrete cross-feature requirement.

## Good / Base / Bad Cases

- Good: derive each request from the completed local history immediately before
  it starts.
- Base: keep render-only message `id`/`status` client-local and out of the API
  contract.
- Bad: persist secrets in browser storage, cache provider data client-side, or
  add a global conversation singleton that obscures lifecycle/refresh behavior.

## Future Trigger

Persistence requires a dedicated design for identity, server session IDs,
backend storage, retention, and LangGraph checkpoint semantics. Do not extend
this hook into an implicit persistence layer.
