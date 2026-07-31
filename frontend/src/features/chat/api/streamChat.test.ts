import { describe, expect, it, vi } from 'vitest';

import {
  ChatClientError,
  parseSseStream,
  streamConversationChat,
} from './streamChat';

const encoder = new TextEncoder();

function createStream(chunks: string[]): ReadableStream<Uint8Array> {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk));
      }
      controller.close();
    },
  });
}

async function collectEvents(
  stream: AsyncIterable<unknown>,
): Promise<unknown[]> {
  const events: unknown[] = [];
  for await (const event of stream) {
    events.push(event);
  }
  return events;
}

describe('parseSseStream', () => {
  it('parses frames split across chunks and preserves escaped newlines', async () => {
    const stream = createStream([
      'event: token\ndata: {"text":"first',
      '\\nsecond"}\n\nevent: done\ndata: {}\n\n',
    ]);

    await expect(collectEvents(parseSseStream(stream))).resolves.toEqual([
      { event: 'token', data: { text: 'first\nsecond' } },
      { event: 'done', data: {} },
    ]);
  });

  it('rejects malformed frames', async () => {
    const stream = createStream(['event: token\ndata: not-json\n\n']);

    await expect(collectEvents(parseSseStream(stream))).rejects.toMatchObject({
      code: 'malformed_stream',
    });
  });
});

describe('streamConversationChat', () => {
  it('surfaces a safe HTTP error envelope', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            code: 'validation_error',
            message: 'Invalid chat.',
          }),
          {
            status: 422,
            headers: { 'Content-Type': 'application/json' },
          },
        ),
      ),
    );

    const events = streamConversationChat(
      'conversation-id',
      'owner-id',
      'Hello',
      new AbortController().signal,
    );

    await expect(collectEvents(events)).rejects.toEqual(
      new ChatClientError('validation_error', 'Invalid chat.'),
    );
  });
});
