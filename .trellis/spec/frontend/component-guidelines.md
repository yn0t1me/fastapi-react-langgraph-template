# Component Guidelines

## Required Patterns

- Components are focused, typed functions with explicit props.
- Repeated chat presentation belongs in semantic components such as
  `ChatMessage`, `ChatMessageList`, and `ChatComposer`, rather than a large
  monolithic `App` JSX tree.
- Use Tailwind utilities. Build conditional class strings with shared `cn` from
  `src/shared/lib/cn.ts`; do not duplicate ad-hoc merge logic.
- Preserve accessible labels and native controls. The composer supports Enter
  to send and Shift+Enter for a newline; an active stream exposes Stop.

## Streaming UI Contract

- Render a clear empty state before messages exist.
- Show a pending assistant message while `status === "streaming"`.
- Disable duplicate sending while streaming, but keep Stop available.
- Show the backend/client safe `code` and `message` state without provider
  details.

## Wrong vs Correct

```tsx
// Wrong: a div pretending to be a button and manually composed classes.
<div onClick={send} className={isBusy ? '...' : '...'}>Send</div>

// Correct: native semantic control with the feature state.
<button type="submit" disabled={isStreaming}>Send</button>
```

## Tests Required

Component tests assert visible behavior: empty/messages/error states, button
availability, keyboard behavior, and the Stop action. Avoid testing Tailwind
implementation strings or hook internals through the DOM.
