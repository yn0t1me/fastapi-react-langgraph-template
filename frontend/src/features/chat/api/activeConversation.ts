const ACTIVE_CONVERSATION_ID_KEY = 'fastapi-langgraph.active_conversation_id';
const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function getActiveConversationId(): string | null {
  const conversationId = window.localStorage.getItem(
    ACTIVE_CONVERSATION_ID_KEY,
  );
  return conversationId !== null && UUID_PATTERN.test(conversationId)
    ? conversationId.toLowerCase()
    : null;
}

export function setActiveConversationId(conversationId: string | null): void {
  if (conversationId === null) {
    window.localStorage.removeItem(ACTIVE_CONVERSATION_ID_KEY);
    return;
  }
  window.localStorage.setItem(ACTIVE_CONVERSATION_ID_KEY, conversationId);
}
