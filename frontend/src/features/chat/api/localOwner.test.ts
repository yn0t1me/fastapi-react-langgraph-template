import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
  getActiveConversationId,
  getLocalOwnerId,
  setActiveConversationId,
} from './localOwner';

const ownerId = '11111111-1111-4111-8111-111111111111';

describe('local conversation storage', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it('creates an owner once and normalizes a persisted UUID', () => {
    vi.spyOn(crypto, 'randomUUID').mockReturnValue(ownerId);
    expect(getLocalOwnerId()).toBe(ownerId);
    window.localStorage.setItem(
      'fastapi-langgraph.local_owner_id',
      ownerId.toUpperCase(),
    );
    expect(getLocalOwnerId()).toBe(ownerId);
  });

  it('only restores valid active conversation IDs and removes cleared values', () => {
    window.localStorage.setItem(
      'fastapi-langgraph.active_conversation_id',
      'bad',
    );
    expect(getActiveConversationId()).toBeNull();
    setActiveConversationId(ownerId.toUpperCase());
    expect(getActiveConversationId()).toBe(ownerId);
    setActiveConversationId(null);
    expect(getActiveConversationId()).toBeNull();
  });
});
