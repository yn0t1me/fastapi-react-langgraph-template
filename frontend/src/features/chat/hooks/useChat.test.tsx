import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { useChat } from './useChat';

const encoder = new TextEncoder();

function responseFromChunks(chunks: string[]): Response {
  return new Response(
    new ReadableStream({
      start(controller) {
        for (const chunk of chunks) {
          controller.enqueue(encoder.encode(chunk));
        }
        controller.close();
      },
    }),
    { status: 200, headers: { 'Content-Type': 'text/event-stream' } },
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('useChat', () => {
  it('accumulates tokens, completes on done, and submits ordered history without a pending assistant', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        responseFromChunks([
          'event: token\ndata: {"text":"Hello"}\n\nevent: done\ndata: {}\n\n',
        ]),
      )
      .mockResolvedValueOnce(
        responseFromChunks([
          'event: token\ndata: {"text":"Again"}\n\nevent: done\ndata: {}\n\n',
        ]),
      );
    vi.stubGlobal('fetch', fetchMock);
    const { result } = renderHook(() => useChat());

    await act(async () => {
      await result.current.send('First');
    });
    await act(async () => {
      await result.current.send('Second');
    });

    expect(
      result.current.messages.map(({ role, content, status }) => ({
        role,
        content,
        status,
      })),
    ).toEqual([
      { role: 'user', content: 'First', status: 'complete' },
      { role: 'assistant', content: 'Hello', status: 'complete' },
      { role: 'user', content: 'Second', status: 'complete' },
      { role: 'assistant', content: 'Again', status: 'complete' },
    ]);
    expect(JSON.parse(String(fetchMock.mock.calls[1]?.[1]?.body))).toEqual({
      messages: [
        { role: 'user', content: 'First' },
        { role: 'assistant', content: 'Hello' },
        { role: 'user', content: 'Second' },
      ],
    });
  });

  it('locks duplicate sends while a stream is active', async () => {
    let releaseStream: (() => void) | undefined;
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        new ReadableStream({
          start(controller) {
            controller.enqueue(
              encoder.encode('event: token\ndata: {"text":"Hi"}\n\n'),
            );
            releaseStream = () => {
              controller.enqueue(encoder.encode('event: done\ndata: {}\n\n'));
              controller.close();
            };
          },
        }),
        { status: 200 },
      ),
    );
    vi.stubGlobal('fetch', fetchMock);
    const { result } = renderHook(() => useChat());

    let sendPromise: Promise<void>;
    act(() => {
      sendPromise = result.current.send('One');
    });
    await waitFor(() => expect(result.current.status).toBe('streaming'));
    await act(async () => {
      await result.current.send('Two');
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await act(async () => {
      releaseStream?.();
      await sendPromise;
    });
    await waitFor(() => expect(result.current.status).toBe('idle'));
  });

  it('stops an active stream without discarding emitted text or showing an error', async () => {
    let rejectStream: ((reason?: unknown) => void) | undefined;
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          new ReadableStream({
            start(controller) {
              controller.enqueue(
                encoder.encode('event: token\ndata: {"text":"Saved"}\n\n'),
              );
              rejectStream = (reason) => controller.error(reason);
            },
          }),
          { status: 200 },
        ),
      ),
    );
    const { result } = renderHook(() => useChat());

    let sendPromise: Promise<void>;
    act(() => {
      sendPromise = result.current.send('Stop me');
    });
    await waitFor(() =>
      expect(result.current.messages[1]?.content).toBe('Saved'),
    );
    act(() => result.current.stop());
    await act(async () => {
      rejectStream?.(new DOMException('Aborted', 'AbortError'));
      await sendPromise;
    });

    await waitFor(() => expect(result.current.status).toBe('idle'));
    expect(result.current.messages[1]).toMatchObject({
      content: 'Saved',
      status: 'complete',
    });
    expect(result.current.error).toBeNull();
  });

  it('exposes safe HTTP errors and does not send whitespace-only input', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({ code: 'validation_error', message: 'Invalid chat.' }),
        {
          status: 422,
          headers: { 'Content-Type': 'application/json' },
        },
      ),
    );
    vi.stubGlobal('fetch', fetchMock);
    const { result } = renderHook(() => useChat());

    await act(async () => {
      await result.current.send('   ');
      await result.current.send('Hello');
    });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(result.current.error).toEqual({
      code: 'validation_error',
      message: 'Invalid chat.',
    });
  });
});
