# Type Safety

## Scenario: Chat Request and SSE Boundary

### 1. Scope / Trigger

The backend Pydantic models are runtime authority, while the chat feature keeps
manually maintained TypeScript counterparts. Network data is untrusted even
when both sides live in this repository.

### 2. Signatures

```ts
type ChatRole = 'user' | 'assistant';
interface ChatRequest { messages: ChatRequestMessage[] }
type ChatStreamEvent =
  | { event: 'token'; data: TokenEventPayload }
  | { event: 'error'; data: ErrorEventPayload }
  | { event: 'done'; data: DoneEventPayload };
```

### 3. Contracts

- Keep request and SSE definitions in `features/chat/types.ts`.
- Any backend schema/event change updates this file and tests in the same
  change. The browser-only `ChatMessage` may add `id` and `status` but those
  fields never go over the network.
- `streamChat.ts` owns runtime validation: unknown event types, malformed
  frames/JSON/payloads, event data after `done`, and a missing final `done` are
  `ChatClientError('malformed_stream', ...)`.
- Non-2xx responses accept only the safe `{code,message}` shape; all other
  bodies map to the generic safe error.

### 4. Validation & Error Matrix

| Input | Result |
|---|---|
| valid `token` with nonempty text | typed token event |
| valid `{}` `done` | typed done event |
| bad frame/JSON/unknown event | `malformed_stream` |
| non-2xx safe JSON | preserve safe `code`/`message` |
| non-2xx arbitrary body | generic safe error |

### 5. Good / Base / Bad Cases

- Good: parse `unknown` JSON with narrow record guards.
- Base: use discriminated unions and exhaust event handling.
- Bad: cast `response.json() as ChatStreamEvent`, use `any`, or assume chunks
  align with SSE frame boundaries.

### 6. Tests Required

Test chunk-split frames, escaped message newlines, malformed frames/payloads,
HTTP safe errors, missing `done`, and events after `done`.

### 7. Wrong vs Correct

```ts
// Wrong
return (await response.json()) as ErrorEventPayload;

// Correct
if (isSafeErrorPayload(payload)) return payload;
return GENERIC_STREAM_ERROR;
```
