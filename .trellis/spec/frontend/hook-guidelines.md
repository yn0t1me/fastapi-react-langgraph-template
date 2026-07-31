# Hook Guidelines

## Scenario: Conversation-Scoped Streaming Orchestration

### 1. Scope / Trigger

`useChat` bridges server-backed conversations, typed POST/SSE transport and
React rendering. It coordinates exactly one active request while the backend
owns durable history and LangGraph checkpoint state.

### 2. Signatures

```ts
interface UseChatResult {
  conversations: ConversationSummary[];
  activeConversation: ConversationDetail | null;
  status: 'idle' | 'loading' | 'streaming';
  error: ErrorEventPayload | null;
  send: (content: string) => Promise<void>;
  resume: () => Promise<void>;
  stop: () => void;
}
```

### 3. Contracts

- Hooks start with `use` and own orchestration, not visual markup. Keep the
  active `AbortController` in a ref to prevent stale Stop/duplicate-send state.
- After authenticated bootstrap, list conversations, then restore a valid
  selected conversation. `create`, `select` and `remove` call API modules, not
  `fetch` directly.
- `send` trims/rejects blank input and passes only `{content}` for one new turn;
  it must never resubmit browser history to a checkpoint-backed reducer.
- Before streaming, add optimistic completed user + streaming assistant rows.
  Tokens append only to that draft; `done` completes normally. `error` is
  terminal even though backend intentionally sends no trailing `done`.
- `stop` aborts controller. On any stream finalization, refresh conversation
  list/detail so persisted `complete` / `interrupted` state replaces optimistic
  temporary rows.
- `resume` has no new user text and is only callable when UI has established the
  final message is `interrupted`; it creates a fresh assistant draft.
- Use AuthProvider's authenticated fetch transport for chat and Account calls so
  every protected request shares one refresh attempt after access expiry.

### 4. Validation & Error Matrix

| Condition | Hook behavior |
| --- | --- |
| Blank content / no active conversation | No request or state change. |
| Active request | Ignore New/send/select/delete/resume actions. |
| Token | Append to matching optimistic assistant draft. |
| Done | Mark optimistic draft complete then refresh persisted detail. |
| SSE error | Expose safe error and stop processing; no false malformed-stream error. |
| Abort | Retain received text, present interrupted state after refresh, no safe error. |
| Client/parser failure | Return idle and expose only safe client error. |

### 5. Good / Base / Bad Cases

- Good: `finally` clears matching active controller and invokes both list/detail
  refresh, even after error or abort.
- Base: use functional state updates for token accumulation.
- Bad: treat every stream as requiring `done` after an `error`, re-enable another
  send before controller clearing, or transform abort into `chat_stream_failed`.

### 6. Tests Required

- Mock list/detail/stream to assert restore, token accumulation, terminal error,
  Stop, duplicate lockout and persisted refresh after finalization.
- Assert Resume starts only from eligible final interrupted state and carries no
  new user content.

### 7. Wrong vs Correct

```ts
// Wrong: backend error lacks done by contract, so parser/hook keeps reading.
if (event.event === 'error') setError(event.data);

// Correct: it is terminal for the request.
if (event.event === 'error') {
  setError(event.data);
  return;
}
```
