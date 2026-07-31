import { useCallback, useEffect, useRef, useState } from 'react';

import {
  createConversation,
  deleteConversation,
  getConversation,
  listConversations,
} from '../api/conversations';
import {
  getActiveConversationId,
  getLocalOwnerId,
  setActiveConversationId,
} from '../api/localOwner';
import {
  ChatClientError,
  streamConversationChat,
  streamConversationResume,
} from '../api/streamChat';
import type {
  ChatStreamEvent,
  ChatMessage,
  ConversationDetail,
  ConversationSummary,
  ErrorEventPayload,
} from '../types';

type ChatStatus = 'idle' | 'loading' | 'streaming';

export interface UseChatResult {
  conversations: ConversationSummary[];
  activeConversation: ConversationDetail | null;
  messages: ChatMessage[];
  status: ChatStatus;
  error: ErrorEventPayload | null;
  create: () => Promise<void>;
  select: (conversationId: string) => Promise<void>;
  remove: () => Promise<void>;
  send: (content: string) => Promise<void>;
  resume: () => Promise<void>;
  stop: () => void;
}

const GENERIC_STREAM_ERROR: ErrorEventPayload = {
  code: 'chat_stream_failed',
  message: 'Unable to generate a response right now.',
};

function now(): string {
  return new Date().toISOString();
}

function createLocalMessage(
  role: ChatMessage['role'],
  content: string,
  status: ChatMessage['status'],
): ChatMessage {
  return { id: crypto.randomUUID(), role, content, status, created_at: now() };
}

function toError(caught: unknown): ErrorEventPayload {
  if (caught instanceof ChatClientError) {
    return { code: caught.code, message: caught.message };
  }
  return GENERIC_STREAM_ERROR;
}

export function useChat(): UseChatResult {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConversation, setActiveConversation] =
    useState<ConversationDetail | null>(null);
  const [status, setStatus] = useState<ChatStatus>('loading');
  const [error, setError] = useState<ErrorEventPayload | null>(null);
  const ownerIdRef = useRef<string | null>(null);
  const activeControllerRef = useRef<AbortController | null>(null);

  const loadConversation = useCallback(async (conversationId: string) => {
    const ownerId = ownerIdRef.current;
    if (ownerId === null) return;
    const conversation = await getConversation(ownerId, conversationId);
    setActiveConversation(conversation);
    setActiveConversationId(conversation.id);
  }, []);

  const refreshConversations = useCallback(async () => {
    const ownerId = ownerIdRef.current;
    if (ownerId === null) return [];
    const nextConversations = await listConversations(ownerId);
    setConversations(nextConversations);
    return nextConversations;
  }, []);

  useEffect(() => {
    let active = true;
    const restore = async () => {
      ownerIdRef.current = getLocalOwnerId();
      try {
        const nextConversations = await refreshConversations();
        const savedConversationId = getActiveConversationId();
        if (
          active &&
          savedConversationId !== null &&
          nextConversations.some(({ id }) => id === savedConversationId)
        ) {
          await loadConversation(savedConversationId);
        } else if (active) {
          setActiveConversation(null);
          setActiveConversationId(null);
        }
      } catch (caught: unknown) {
        if (active) setError(toError(caught));
      } finally {
        if (active) setStatus('idle');
      }
    };
    void restore();
    return () => {
      active = false;
      activeControllerRef.current?.abort();
    };
  }, [loadConversation, refreshConversations]);

  const create = useCallback(async () => {
    const ownerId = ownerIdRef.current;
    if (ownerId === null || status === 'streaming') return;
    setStatus('loading');
    setError(null);
    try {
      const conversation = await createConversation(ownerId);
      await refreshConversations();
      await loadConversation(conversation.id);
    } catch (caught: unknown) {
      setError(toError(caught));
    } finally {
      setStatus('idle');
    }
  }, [loadConversation, refreshConversations, status]);

  const select = useCallback(
    async (conversationId: string) => {
      if (status === 'streaming' || conversationId === activeConversation?.id) {
        return;
      }
      setStatus('loading');
      setError(null);
      try {
        await loadConversation(conversationId);
      } catch (caught: unknown) {
        setError(toError(caught));
      } finally {
        setStatus('idle');
      }
    },
    [activeConversation?.id, loadConversation, status],
  );

  const remove = useCallback(async () => {
    const ownerId = ownerIdRef.current;
    const conversationId = activeConversation?.id;
    if (
      ownerId === null ||
      conversationId === undefined ||
      status === 'streaming'
    ) {
      return;
    }
    setStatus('loading');
    setError(null);
    try {
      await deleteConversation(ownerId, conversationId);
      setActiveConversation(null);
      setActiveConversationId(null);
      await refreshConversations();
    } catch (caught: unknown) {
      setError(toError(caught));
    } finally {
      setStatus('idle');
    }
  }, [activeConversation?.id, refreshConversations, status]);

  const runStream = useCallback(
    async (
      start: (signal: AbortSignal) => AsyncGenerator<ChatStreamEvent>,
      includeUser: string | null,
    ) => {
      const conversation = activeConversation;
      if (conversation === null || activeControllerRef.current !== null) return;

      const controller = new AbortController();
      activeControllerRef.current = controller;
      const assistantMessage = createLocalMessage('assistant', '', 'streaming');
      setActiveConversation((current) =>
        current === null
          ? current
          : {
              ...current,
              messages: [
                ...current.messages,
                ...(includeUser === null
                  ? []
                  : [createLocalMessage('user', includeUser, 'complete')]),
                assistantMessage,
              ],
            },
      );
      setStatus('streaming');
      setError(null);

      try {
        for await (const event of start(controller.signal)) {
          if (event.event === 'token') {
            setActiveConversation((current) =>
              current === null
                ? current
                : {
                    ...current,
                    messages: current.messages.map((message) =>
                      message.id === assistantMessage.id
                        ? {
                            ...message,
                            content: message.content + event.data.text,
                          }
                        : message,
                    ),
                  },
            );
          } else if (event.event === 'error') {
            setError(event.data);
            return;
          }
        }
      } catch (caught: unknown) {
        if (!controller.signal.aborted) setError(toError(caught));
      } finally {
        const interrupted = controller.signal.aborted;
        setActiveConversation((current) =>
          current === null
            ? current
            : {
                ...current,
                messages: current.messages.map((message) =>
                  message.id === assistantMessage.id &&
                  message.status === 'streaming'
                    ? {
                        ...message,
                        status: interrupted ? 'interrupted' : 'complete',
                      }
                    : message,
                ),
              },
        );
        if (activeControllerRef.current === controller) {
          activeControllerRef.current = null;
          setStatus('idle');
          void refreshConversations();
          void loadConversation(conversation.id);
        }
      }
    },
    [activeConversation, loadConversation, refreshConversations],
  );

  const send = useCallback(
    async (rawContent: string) => {
      const content = rawContent.trim();
      const ownerId = ownerIdRef.current;
      const conversationId = activeConversation?.id;
      if (
        content.length === 0 ||
        ownerId === null ||
        conversationId === undefined ||
        status === 'streaming'
      ) {
        return;
      }
      await runStream(
        (signal) =>
          streamConversationChat(conversationId, ownerId, content, signal),
        content,
      );
    },
    [activeConversation?.id, runStream, status],
  );

  const resume = useCallback(async () => {
    const ownerId = ownerIdRef.current;
    const conversationId = activeConversation?.id;
    if (
      ownerId === null ||
      conversationId === undefined ||
      status === 'streaming'
    ) {
      return;
    }
    await runStream(
      (signal) => streamConversationResume(conversationId, ownerId, signal),
      null,
    );
  }, [activeConversation?.id, runStream, status]);

  const stop = useCallback(() => activeControllerRef.current?.abort(), []);

  return {
    conversations,
    activeConversation,
    messages: activeConversation?.messages ?? [],
    status,
    error,
    create,
    select,
    remove,
    send,
    resume,
    stop,
  };
}
