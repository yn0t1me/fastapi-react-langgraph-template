import type {
  ChatStreamEvent,
  DoneEventPayload,
  ErrorEventPayload,
  TokenEventPayload,
} from '../types';
import { csrfHeader } from '../../auth/api/auth';

const CONVERSATIONS_PATH = '/api/v1/conversations';
const GENERIC_STREAM_ERROR = {
  code: 'chat_stream_failed',
  message: 'Unable to generate a response right now.',
} as const;

export class ChatClientError extends Error {
  readonly code: string;

  constructor(code: string, message: string) {
    super(message);
    this.name = 'ChatClientError';
    this.code = code;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isSafeErrorPayload(value: unknown): value is ErrorEventPayload {
  return (
    isRecord(value) &&
    typeof value.code === 'string' &&
    value.code.length > 0 &&
    typeof value.message === 'string' &&
    value.message.length > 0
  );
}

function isTokenPayload(value: unknown): value is TokenEventPayload {
  return (
    isRecord(value) && typeof value.text === 'string' && value.text.length > 0
  );
}

function parseEventFrame(frame: string): ChatStreamEvent {
  const lines = frame.split('\n').map((line) => line.replace(/\r$/, ''));
  const eventLine = lines[0];
  const dataLine = lines[1];

  if (
    lines.length !== 2 ||
    eventLine === undefined ||
    dataLine === undefined ||
    !eventLine.startsWith('event: ') ||
    !dataLine.startsWith('data: ')
  ) {
    throw new ChatClientError(
      'malformed_stream',
      'The chat stream was malformed.',
    );
  }

  const event = eventLine.slice('event: '.length);
  let payload: unknown;

  try {
    payload = JSON.parse(dataLine.slice('data: '.length));
  } catch {
    throw new ChatClientError(
      'malformed_stream',
      'The chat stream was malformed.',
    );
  }

  if (event === 'token') {
    if (!isTokenPayload(payload)) {
      throw new ChatClientError(
        'malformed_stream',
        'The chat stream was malformed.',
      );
    }
    return { event, data: payload };
  }

  if (event === 'error') {
    if (!isSafeErrorPayload(payload)) {
      throw new ChatClientError(
        'malformed_stream',
        'The chat stream was malformed.',
      );
    }
    return { event, data: payload };
  }

  if (event === 'done') {
    if (!isRecord(payload) || Object.keys(payload).length !== 0) {
      throw new ChatClientError(
        'malformed_stream',
        'The chat stream was malformed.',
      );
    }
    return { event, data: payload as DoneEventPayload };
  }

  throw new ChatClientError(
    'malformed_stream',
    'The chat stream was malformed.',
  );
}

export async function* parseSseStream(
  stream: ReadableStream<Uint8Array>,
): AsyncGenerator<ChatStreamEvent> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let sawDone = false;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        buffer += decoder.decode();
        break;
      }
      buffer += decoder.decode(value, { stream: true });

      while (true) {
        const frameEnd = buffer.indexOf('\n\n');
        if (frameEnd === -1) {
          break;
        }
        const frame = buffer.slice(0, frameEnd);
        buffer = buffer.slice(frameEnd + 2);
        if (frame.length === 0) {
          continue;
        }
        const event = parseEventFrame(frame);
        if (sawDone) {
          throw new ChatClientError(
            'malformed_stream',
            'The chat stream was malformed.',
          );
        }
        if (event.event === 'done') {
          sawDone = true;
        }
        yield event;
      }
    }

    if (buffer.replace(/\r?\n/g, '').length > 0 || !sawDone) {
      throw new ChatClientError(
        'malformed_stream',
        'The chat stream was malformed.',
      );
    }
  } finally {
    reader.releaseLock();
  }
}

async function parseHttpError(response: Response): Promise<ErrorEventPayload> {
  try {
    const payload: unknown = await response.json();
    if (isSafeErrorPayload(payload)) {
      return payload;
    }
  } catch {
    // Non-JSON failures intentionally use the public generic error below.
  }
  return GENERIC_STREAM_ERROR;
}

async function* streamConversation(
  path: string,
  body: object | undefined,
  signal: AbortSignal,
  fetcher: typeof fetch = fetch,
): AsyncGenerator<ChatStreamEvent> {
  const response = await fetcher(path, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...csrfHeader(),
    },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    signal,
  });

  if (!response.ok) {
    const error = await parseHttpError(response);
    throw new ChatClientError(error.code, error.message);
  }
  if (response.body === null) {
    throw new ChatClientError(
      'malformed_stream',
      'The chat stream was malformed.',
    );
  }

  yield* parseSseStream(response.body);
}

export function streamConversationChat(
  conversationId: string,
  content: string,
  signal: AbortSignal,
  fetcher?: typeof fetch,
): AsyncGenerator<ChatStreamEvent> {
  return streamConversation(
    `${CONVERSATIONS_PATH}/${conversationId}/chat/stream`,
    { content },
    signal,
    fetcher,
  );
}

export function streamConversationResume(
  conversationId: string,
  signal: AbortSignal,
  fetcher?: typeof fetch,
): AsyncGenerator<ChatStreamEvent> {
  return streamConversation(
    `${CONVERSATIONS_PATH}/${conversationId}/resume/stream`,
    undefined,
    signal,
    fetcher,
  );
}
