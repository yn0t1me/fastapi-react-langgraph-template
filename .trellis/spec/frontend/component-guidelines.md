# Component Guidelines

## Required Patterns

- Components are focused, typed functions with explicit props. `App.tsx`
  composes conversation navigation and the chat feature; it does not parse SSE
  or issue API requests directly.
- Repeated presentation belongs in semantic components such as `ChatMessage`,
  `ChatMessageList` and `ChatComposer`, not one monolithic JSX tree.
- Use Tailwind utilities and shared `cn` for conditional class composition. Keep
  accessible labels and native controls.
- Conversation navigation provides New, current selection, and Delete. Delete
  must call a clear native/custom confirmation stating that messages and
  checkpoints are permanently unrecoverable.
- Unauthenticated UI provides typed login/registration forms; authenticated
  navigation exposes safe email, Account and sign-out. Account supports device
  revocation but never displays token values, IP address or precise location.

## Durable Streaming UI Contract

- Show an empty prompt until a conversation is selected and a clear empty-state
  within a conversation with no messages.
- Render statuses distinctly enough to identify a streaming draft and an
  interrupted historical answer.
- Expose Resume only when the interrupted assistant message is the final message
  in the active conversation. It must be unavailable while loading/streaming.
- Disable New/select/delete/send duplicate actions during a stream; retain Stop.
- Display backend/client safe error messages only, without provider/database
  details. The composer supports Enter send and Shift+Enter newline.

## Wrong vs Correct

```tsx
// Wrong: deleting durable data without a clear confirmation.
<button onClick={() => void remove()}>Delete</button>

// Correct: explain permanent impact before invoking the hook action.
if (window.confirm('Delete this conversation permanently? Its messages and checkpoints cannot be restored.')) {
  void remove();
}
```

## Tests Required

Component tests assert visible empty/history/status/error behavior, conversation
controls, confirmation-gated deletion, Resume eligibility, keyboard behavior and
Stop availability. Avoid testing Tailwind implementation strings or hook internals
through the DOM.
