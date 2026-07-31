import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useChat } from './useChat';

const encoder = new TextEncoder();
const conversationId = '22222222-2222-4222-8222-222222222222';

function jsonResponse(value: unknown, status = 200): Response {
  return new Response(JSON.stringify(value), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function streamResponse(chunks: string[]): Response {
  return new Response(
    new ReadableStream({
      start(controller) {
        for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
        controller.close();
      },
    }),
    { status: 200, headers: { 'Content-Type': 'text/event-stream' } },
  );
}

function conversation(messages: unknown[] = []) {
  return {
    id: conversationId,
    title: 'Saved conversation',
    created_at: '2026-07-30T00:00:00Z',
    updated_at: '2026-07-30T00:00:00Z',
    messages,
  };
}

beforeEach(() => {
  window.localStorage.clear();
  Object.defineProperty(document, 'cookie', {
    configurable: true,
    value: 'template_csrf_token=test-csrf',
  });
});

afterEach(() => vi.unstubAllGlobals());

describe('useChat', () => {
  it('restores the selected conversation and sends one authenticated persisted turn', async () => {
    window.localStorage.setItem(
      'fastapi-langgraph.active_conversation_id',
      conversationId,
    );
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse([conversation()]))
      .mockResolvedValueOnce(
        jsonResponse(
          conversation([
            {
              id: 'message-1',
              role: 'user',
              status: 'complete',
              content: 'Earlier',
              created_at: '2026-07-30T00:00:00Z',
            },
          ]),
        ),
      )
      .mockResolvedValueOnce(
        streamResponse([
          'event: token\ndata: {"text":"Answer"}\n\nevent: done\ndata: {}\n\n',
        ]),
      )
      .mockResolvedValueOnce(jsonResponse([conversation()]))
      .mockResolvedValueOnce(
        jsonResponse(
          conversation([
            {
              id: 'interrupted-1',
              role: 'assistant',
              status: 'interrupted',
              content: 'Saved',
              created_at: '2026-07-30T00:00:00Z',
            },
          ]),
        ),
      );
    vi.stubGlobal('fetch', fetchMock);
    const { result } = renderHook(() => useChat());

    await waitFor(() =>
      expect(result.current.activeConversation?.id).toBe(conversationId),
    );
    await act(async () => result.current.send('New turn'));

    const request = fetchMock.mock.calls[2]?.[1] as RequestInit;
    expect(request.credentials).toBe('include');
    expect(request.headers).toMatchObject({ 'X-CSRF-Token': 'test-csrf' });
    expect(JSON.parse(String(request.body))).toEqual({ content: 'New turn' });
    expect(String(fetchMock.mock.calls[2]?.[0])).toContain('/chat/stream');
  });

  it('keeps partial text as interrupted after Stop without a visible error', async () => {
    let failStream: ((reason?: unknown) => void) | undefined;
    window.localStorage.setItem(
      'fastapi-langgraph.active_conversation_id',
      conversationId,
    );
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse([conversation()]))
      .mockResolvedValueOnce(jsonResponse(conversation()))
      .mockResolvedValueOnce(
        new Response(
          new ReadableStream({
            start(controller) {
              controller.enqueue(
                encoder.encode('event: token\ndata: {"text":"Saved"}\n\n'),
              );
              failStream = (reason) => controller.error(reason);
            },
          }),
          { status: 200 },
        ),
      )
      .mockResolvedValueOnce(jsonResponse([conversation()]))
      .mockResolvedValueOnce(
        jsonResponse(
          conversation([
            {
              id: 'interrupted-1',
              role: 'assistant',
              status: 'interrupted',
              content: 'Saved',
              created_at: '2026-07-30T00:00:00Z',
            },
          ]),
        ),
      );
    vi.stubGlobal('fetch', fetchMock);
    const { result } = renderHook(() => useChat());

    await waitFor(() =>
      expect(result.current.activeConversation?.id).toBe(conversationId),
    );
    let promise: Promise<void>;
    act(() => {
      promise = result.current.send('Stop me');
    });
    await waitFor(() =>
      expect(result.current.messages.at(-1)?.content).toBe('Saved'),
    );
    act(() => result.current.stop());
    await act(async () => {
      failStream?.(new DOMException('Aborted', 'AbortError'));
      await promise;
    });

    expect(result.current.messages.at(-1)).toMatchObject({
      content: 'Saved',
      status: 'interrupted',
    });
    expect(result.current.error).toBeNull();
  });

  it('resumes the active interrupted conversation through its dedicated endpoint', async () => {
    window.localStorage.setItem(
      'fastapi-langgraph.active_conversation_id',
      conversationId,
    );
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse([conversation()]))
      .mockResolvedValueOnce(
        jsonResponse(
          conversation([
            {
              id: 'interrupted-1',
              role: 'assistant',
              status: 'interrupted',
              content: 'Partial',
              created_at: '2026-07-30T00:00:00Z',
            },
          ]),
        ),
      )
      .mockResolvedValueOnce(streamResponse(['event: done\ndata: {}\n\n']))
      .mockResolvedValueOnce(jsonResponse([conversation()]))
      .mockResolvedValueOnce(jsonResponse(conversation()));
    vi.stubGlobal('fetch', fetchMock);
    const { result } = renderHook(() => useChat());

    await waitFor(() =>
      expect(result.current.activeConversation?.id).toBe(conversationId),
    );
    await act(async () => result.current.resume());

    expect(String(fetchMock.mock.calls[2]?.[0])).toContain('/resume/stream');
    expect((fetchMock.mock.calls[2]?.[1] as RequestInit).headers).toMatchObject(
      {
        'X-CSRF-Token': 'test-csrf',
      },
    );
  });

  it('preserves the server SSE error instead of replacing it as malformed', async () => {
    window.localStorage.setItem(
      'fastapi-langgraph.active_conversation_id',
      conversationId,
    );
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse([conversation()]))
      .mockResolvedValueOnce(jsonResponse(conversation()))
      .mockResolvedValueOnce(
        streamResponse([
          'event: error\ndata: {"code":"chat_stream_failed","message":"Safe failure"}\n\n',
        ]),
      )
      .mockResolvedValueOnce(jsonResponse([conversation()]))
      .mockResolvedValueOnce(jsonResponse(conversation()));
    vi.stubGlobal('fetch', fetchMock);
    const { result } = renderHook(() => useChat());

    await waitFor(() =>
      expect(result.current.activeConversation?.id).toBe(conversationId),
    );
    await act(async () => result.current.send('Fail safely'));

    expect(result.current.error).toEqual({
      code: 'chat_stream_failed',
      message: 'Safe failure',
    });
  });
});
