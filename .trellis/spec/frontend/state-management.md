# State Management

## Scenario: Durable Local Conversations

### 1. Scope / Trigger

The browser now renders durable server conversations instead of treating
in-memory message history as truth. It needs lightweight browser isolation and
selection restoration without ever storing provider/database credentials or
mistaking the local owner ID for authentication.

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

Only these UUID-shaped values may enter localStorage:

```text
fastapi-langgraph.local_owner_id
fastapi-langgraph.active_conversation_id
```

### 3. Contracts

- `getLocalOwnerId()` creates/persists a random UUID on first use. It is a
  development browser-isolation value, not a credential or security claim.
- All conversation requests include it as `X-Local-Owner-Id`; the backend is
  source of truth for summaries, messages, roles, statuses and timestamps.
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
| Missing/invalid stored owner ID | Generate and persist a new UUID. |
| Missing/invalid/deleted active ID | Clear active selection after list load. |
| Active stream | Block New/select/delete/duplicate send; retain Stop. |
| SSE `error` | Show safe error, stop parsing immediately, then refresh persisted state. |
| Fetch abort | No public error; local draft becomes interrupted until server refresh. |
| Resume unavailable | Do not render Resume control. |

### 5. Good / Base / Bad Cases

- Good: store only owner/selected UUIDs and fetch conversations/messages after
  refresh, selection and stream finalization.
- Base: use feature-local React state; no global store is needed for this one
  feature.
- Bad: store messages, model settings, API keys, database URLs, or credentials
  in localStorage; trust a conversation ID without sending its owner header.

### 6. Tests Required

- Test UUID creation/validation/storage, active restoration/clearing, owner
  header use, New/select/permanent Delete and server history rendering.
- Test optimistic stream behavior, Stop, safe error terminal handling, refresh
  reconciliation and last-interrupted-only Resume visibility.

### 7. Wrong vs Correct

```ts
// Wrong: browser history becomes the durable request source.
streamConversationChat(id, ownerId, allMessages);

// Correct: send one new turn; the stored thread supplies prior graph state.
streamConversationChat(conversationId, ownerId, content, signal);
```
