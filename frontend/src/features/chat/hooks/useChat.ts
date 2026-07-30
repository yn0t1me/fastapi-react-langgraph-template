import { useCallback, useRef, useState } from 'react';

import { ChatClientError, streamChat } from '../api/streamChat';
import type { ChatMessage, ChatRequest, ErrorEventPayload } from '../types';

type ChatStatus = 'idle' | 'streaming';

export interface UseChatResult {
  messages: ChatMessage[];
  status: ChatStatus;
  error: ErrorEventPayload | null;
  send: (content: string) => Promise<void>;
  stop: () => void;
}

function createMessage(
  role: ChatMessage['role'],
  content: string,
  status: ChatMessage['status'],
): ChatMessage {
  return {
    id: crypto.randomUUID(),
    role,
    content,
    status,
  };
}

function toRequest(messages: ChatMessage[]): ChatRequest {
  return {
    messages: messages
      .filter((message) => message.status === 'complete')
      .map(({ role, content }) => ({ role, content })),
  };
}

export function useChat(): UseChatResult {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [status, setStatus] = useState<ChatStatus>('idle');
  const [error, setError] = useState<ErrorEventPayload | null>(null);
  const activeControllerRef = useRef<AbortController | null>(null);
  const messagesRef = useRef<ChatMessage[]>([]);

  const updateMessages = useCallback(
    (updater: (current: ChatMessage[]) => ChatMessage[]) => {
      setMessages((current) => {
        const next = updater(current);
        messagesRef.current = next;
        return next;
      });
    },
    [],
  );

  const stop = useCallback(() => {
    activeControllerRef.current?.abort();
  }, []);

  const send = useCallback(
    async (rawContent: string) => {
      const content = rawContent.trim();
      if (content.length === 0 || activeControllerRef.current !== null) {
        return;
      }

      const controller = new AbortController();
      activeControllerRef.current = controller;
      const userMessage = createMessage('user', content, 'complete');
      const assistantMessage = createMessage('assistant', '', 'streaming');
      const request = toRequest([...messagesRef.current, userMessage]);

      updateMessages((current) => [...current, userMessage, assistantMessage]);
      setStatus('streaming');
      setError(null);

      try {
        for await (const event of streamChat(request, controller.signal)) {
          if (event.event === 'token') {
            updateMessages((current) =>
              current.map((message) =>
                message.id === assistantMessage.id
                  ? { ...message, content: message.content + event.data.text }
                  : message,
              ),
            );
            continue;
          }
          if (event.event === 'error') {
            setError(event.data);
            return;
          }
          updateMessages((current) =>
            current.map((message) =>
              message.id === assistantMessage.id
                ? { ...message, status: 'complete' }
                : message,
            ),
          );
          return;
        }
      } catch (caughtError: unknown) {
        if (!controller.signal.aborted) {
          if (caughtError instanceof ChatClientError) {
            setError({ code: caughtError.code, message: caughtError.message });
          } else {
            setError({
              code: 'chat_stream_failed',
              message: 'Unable to generate a response right now.',
            });
          }
        }
      } finally {
        if (activeControllerRef.current === controller) {
          activeControllerRef.current = null;
          setStatus('idle');
          updateMessages((current) =>
            current.map((message) =>
              message.id === assistantMessage.id &&
              message.status === 'streaming'
                ? { ...message, status: 'complete' }
                : message,
            ),
          );
        }
      }
    },
    [updateMessages],
  );

  return { messages, status, error, send, stop };
}
