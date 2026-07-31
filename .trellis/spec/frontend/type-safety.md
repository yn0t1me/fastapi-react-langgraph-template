# Type Safety

## Scenario: Conversation API and SSE Boundary

### 1. Scope / Trigger

Backend Pydantic models are runtime authority, while TypeScript maintains narrow
counterparts for conversation and stream data. Network payloads remain untrusted
even inside this repository; persisted server IDs/status must not be replaced by
unchecked browser assumptions.

### 2. Signatures

```ts
type ChatRole = 'user' | 'assistant';
type ChatMessageStatus = 'complete' | 'streaming' | 'interrupted';
interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[];
}
interface ConversationChatRequest { content: string }
type ChatStreamEvent =
  | { event: 'token'; data: TokenEventPayload }
  | { event: 'error'; data: ErrorEventPayload }
  | { event: 'done'; data: DoneEventPayload };
```

### 3. Contracts

- Keep feature transport types in `features/chat/types.ts`; `conversations.ts`
  runtime-validates list/detail/message JSON and `streamChat.ts` runtime-validates
  SSE frames.
- Conversation/auth requests use `credentials: 'include'`; unsafe requests copy
  only the readable CSRF cookie into `X-CSRF-Token`. Streaming chat carries body
  `{content}` and Resume has no body. The browser never serializes `thread_id`,
  owner IDs, access/refresh token values, credentials or full history.
- Valid response message statuses are exactly `complete`, `streaming`,
  `interrupted`; unknown roles/statuses are malformed responses.
- Non-2xx responses accept only safe `{code,message}`; all other bodies map to
  a generic safe client error.
- A stream error is terminal by protocol and has no `done`; parser/hook must
  preserve that safe error rather than reporting false `malformed_stream`.
- Outside error termination, unknown event type, malformed JSON/payload, event
  after `done`, remaining partial frame, or missing `done` is
  `ChatClientError('malformed_stream', ...)`.

### 4. Validation & Error Matrix

| Input | Result |
| --- | --- |
| Valid list/detail/message shape | Typed conversation data |
| Unknown role/status/missing field | `malformed_response` |
| Valid token / `{}` done | Typed stream event |
| Valid safe SSE error | Safe terminal hook error, no required done |
| Bad SSE JSON/frame/event or absent done after normal stream | `malformed_stream` |
| Non-2xx safe JSON | Preserve safe code/message |
| Non-2xx arbitrary body | Generic conversation/stream error |

### 5. Good / Base / Bad Cases

- Good: parse `unknown` with record/array guards before state update.
- Base: use discriminated unions and exhaustive event handling.
- Bad: cast `response.json()` / SSE payload to a type, use `any`, or assume
  readable-stream chunks align with SSE event frames.

### 6. Tests Required

- Test valid/malformed conversation responses, owner header behavior and generic
  non-2xx errors.
- Test chunk-split frames, escaped text, safe SSE error without done, missing
  done in a normal stream, malformed frames/payloads and events after done.

### 7. Wrong vs Correct

```ts
// Wrong: accepts arbitrary JSON as persisted conversation state.
return (await response.json()) as ConversationDetail;

// Correct: narrow unknown data before exposing it to React state.
return parseJson(response, isConversationDetail);
```
