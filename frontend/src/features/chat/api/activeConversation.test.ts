import { afterEach, describe, expect, it } from 'vitest';
import {
  getActiveConversationId,
  setActiveConversationId,
} from './activeConversation';

const conversationId = '22222222-2222-4222-8222-222222222222';

afterEach(() => window.localStorage.clear());

describe('active conversation storage', () => {
  it('accepts only UUID-shaped active conversation IDs', () => {
    window.localStorage.setItem(
      'fastapi-langgraph.active_conversation_id',
      'not-an-id',
    );
    expect(getActiveConversationId()).toBeNull();

    setActiveConversationId(conversationId.toUpperCase());
    expect(getActiveConversationId()).toBe(conversationId);
  });

  it('removes the active selection without storing authentication state', () => {
    setActiveConversationId(conversationId);
    setActiveConversationId(null);
    expect(window.localStorage).toHaveLength(0);
  });
});
