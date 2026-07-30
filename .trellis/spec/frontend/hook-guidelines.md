# Hook Guidelines

## Scenario: Streaming Chat Orchestration

### 1. Scope / Trigger

`useChat` bridges the typed SSE client and React rendering. It must manage a
single active request without putting long-lived conversation state on the
server.

### 2. Signatures

```ts
interface UseChatResult {
  messages: ChatMessage[];
  status: 'idle' | 'streaming';
  error: ErrorEventPayload | null;
  send: (content: string) => Promise<void>;
  stop: () => void;
}
```

### 3. Contracts

- Hooks start with `use` and own stateful orchestration, not visual markup.
- `send` trims input, ignores blank input and duplicate sends, then creates a
  completed user message plus a streaming assistant placeholder.
- The request contains completed history plus the new user message; it never
  includes the pending assistant placeholder.
- `token` appends text, `done` completes the placeholder, and safe `error`
  becomes hook error state.
- `stop` aborts the active `AbortController`; received text remains usable and
  cancellation does not become a visible error.

### 4. Validation & Error Matrix

| Condition | Hook behavior |
|---|---|
| Blank input | no request or state change |
| Active request | ignore another `send` |
| Token | append to matching placeholder |
| Done | complete placeholder and return idle |
| Abort | retain content, complete placeholder, return idle |
| Client/SSE failure | return idle and expose safe error |

### 5. Good / Base / Bad Cases

- Good: store the active controller in a ref so Stop and duplicate-send checks
  observe current work without stale closures.
- Base: use functional state updates for token accumulation.
- Bad: submit a pending assistant message back to the API or display an abort
  as `chat_stream_failed`.

### 6. Tests Required

Mock the stream and assert token accumulation, complete ordered history,
duplicate lockout, Stop behavior, blank input rejection, and safe error state.

### 7. Wrong vs Correct

```ts
// Wrong: this sends the placeholder too.
messages: allMessages.map(toRequestMessage)

// Correct
messages: messages.filter((message) => message.status === 'complete')
```
