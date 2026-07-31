# State Management

## Scenario: Durable Local Conversations

### 1. Scope / Trigger

The browser renders durable server conversations and cookie-authenticated user
state instead of treating memory/local owner IDs as truth. It must restore
identity safely without ever storing provider/database credentials or tokens.

### 2. Signatures

```ts
interface UseChatResult {
  conversations: ConversationSummary[];
  activeConversation: ConversationDetail | null;
  messages: ChatMessage[];
  status: 'idle' | 'loading' | 'streaming';
  create: () => Promise<void>;
  select: (conversationId: string) => Promise<void>;
  remove: () => Promise<void>;
  send: (content: string) => Promise<void>;
  resume: () => Promise<void>;
  stop: () => void;
}
```

Only this UUID-shaped value may enter localStorage:

```text
fastapi-langgraph.active_conversation_id
```

### 3. Contracts

- AuthProvider owns `loading|authenticated|unauthenticated`, safe user DTO and
  a single-flight refresh promise. Access/refresh tokens remain HttpOnly cookie
  values; the readable CSRF cookie is only copied to unsafe request headers.
- All conversation requests use `credentials: 'include'`; the backend verified
  access JWT is the source of owner identity, summaries, messages and status.
- On initialization, load the list and restore active ID only when it still
  belongs to the list. A missing/deleted/foreign saved ID clears active state.
- `New` creates server state; `select` fetches server history; `remove` first
  receives UI confirmation, then permanently deletes server state and clears
  active storage.
- During a stream, render local optimistic user/draft rows, then refresh list
  and active detail in `finally` so temporary IDs/states reconcile to persisted
  rows. Stop aborts fetch; received text stays visible as `interrupted`.
- Resume is offered only for the last persisted `interrupted` assistant row;
  it starts a new assistant draft and never mutates the old interrupted row.

### 4. Validation & Error Matrix

| Condition | Hook/UI behavior |
| --- | --- |
| Initial `/auth/me` 401 | Attempt one shared refresh, then retry or end session. |
| Missing/invalid/deleted active ID | Clear active selection after list load. |
| Active stream | Block New/select/delete/duplicate send; retain Stop. |
| SSE `error` | Show safe error, stop parsing immediately, then refresh persisted state. |
| Fetch abort | No public error; local draft becomes interrupted until server refresh. |
| Resume unavailable | Do not render Resume control. |

### 5. Good / Base / Bad Cases

- Good: store only selected UUID and fetch conversations/messages after
  refresh, selection and stream finalization.
- Base: use feature-local React state; no global store is needed for this one
  feature.
- Bad: store messages, token values, model settings, API keys, database URLs,
  or credentials in localStorage; send a browser owner ID or trust a
  conversation/family ID without the authenticated transport.

### 6. Tests Required

- Test active UUID validation/storage, auth bootstrap/refresh/session-ended
  states, CSRF/credentials transport, New/select/permanent Delete and history.
- Test optimistic stream behavior, Stop, safe error terminal handling, refresh
  reconciliation and last-interrupted-only Resume visibility.

### 7. Wrong vs Correct

```ts
// Wrong: browser history becomes the durable request source.
streamConversationChat(id, allMessages);

// Correct: send one new turn; the stored thread supplies prior graph state.
streamConversationChat(conversationId, content, signal);
```
