const LOCAL_OWNER_ID_KEY = 'fastapi-langgraph.local_owner_id';
const ACTIVE_CONVERSATION_ID_KEY = 'fastapi-langgraph.active_conversation_id';
const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isUuid(value: string | null): value is string {
  return value !== null && UUID_PATTERN.test(value);
}

export function getLocalOwnerId(): string {
  const storedOwnerId = window.localStorage.getItem(LOCAL_OWNER_ID_KEY);
  if (isUuid(storedOwnerId)) {
    return storedOwnerId.toLowerCase();
  }

  const ownerId = crypto.randomUUID();
  window.localStorage.setItem(LOCAL_OWNER_ID_KEY, ownerId);
  return ownerId;
}

export function getActiveConversationId(): string | null {
  const conversationId = window.localStorage.getItem(
    ACTIVE_CONVERSATION_ID_KEY,
  );
  return isUuid(conversationId) ? conversationId.toLowerCase() : null;
}

export function setActiveConversationId(conversationId: string | null): void {
  if (conversationId === null) {
    window.localStorage.removeItem(ACTIVE_CONVERSATION_ID_KEY);
    return;
  }
  window.localStorage.setItem(ACTIVE_CONVERSATION_ID_KEY, conversationId);
}
