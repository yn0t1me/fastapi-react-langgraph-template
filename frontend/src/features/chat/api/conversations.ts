import type {
  ChatMessage,
  ConversationDetail,
  ConversationSummary,
  ErrorEventPayload,
} from '../types';
import { ChatClientError } from './streamChat';
import { csrfHeader } from '../../auth/api/auth';

const CONVERSATIONS_PATH = '/api/v1/conversations';
const GENERIC_API_ERROR: ErrorEventPayload = {
  code: 'conversation_request_failed',
  message: 'Unable to update conversations right now.',
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isString(value: unknown): value is string {
  return typeof value === 'string';
}

function isSafeErrorPayload(value: unknown): value is ErrorEventPayload {
  return (
    isRecord(value) &&
    isString(value.code) &&
    value.code.length > 0 &&
    isString(value.message) &&
    value.message.length > 0
  );
}

function isConversationSummary(value: unknown): value is ConversationSummary {
  return (
    isRecord(value) &&
    isString(value.id) &&
    isString(value.title) &&
    isString(value.created_at) &&
    isString(value.updated_at)
  );
}

function isChatMessage(value: unknown): value is ChatMessage {
  return (
    isRecord(value) &&
    isString(value.id) &&
    (value.role === 'user' || value.role === 'assistant') &&
    (value.status === 'complete' ||
      value.status === 'streaming' ||
      value.status === 'interrupted') &&
    isString(value.content) &&
    isString(value.created_at)
  );
}

function isConversationDetail(value: unknown): value is ConversationDetail {
  return (
    isConversationSummary(value) &&
    isRecord(value) &&
    Array.isArray(value.messages) &&
    value.messages.every(isChatMessage)
  );
}

async function parseError(response: Response): Promise<ErrorEventPayload> {
  try {
    const payload: unknown = await response.json();
    if (isSafeErrorPayload(payload)) {
      return payload;
    }
  } catch {
    // Keep server internals out of the browser error state.
  }
  return GENERIC_API_ERROR;
}

async function request(
  path = CONVERSATIONS_PATH,
  options: RequestInit = {},
  fetcher: typeof fetch = fetch,
): Promise<Response> {
  const response = await fetcher(path, {
    ...options,
    credentials: 'include',
    headers: {
      ...options.headers,
      ...(options.method === 'POST' || options.method === 'DELETE'
        ? csrfHeader()
        : {}),
    },
  });
  if (!response.ok) {
    const error = await parseError(response);
    throw new ChatClientError(error.code, error.message);
  }
  return response;
}

async function parseJson<T>(
  response: Response,
  isExpected: (value: unknown) => value is T,
): Promise<T> {
  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new ChatClientError(
      'malformed_response',
      'The conversation response was malformed.',
    );
  }
  if (!isExpected(payload)) {
    throw new ChatClientError(
      'malformed_response',
      'The conversation response was malformed.',
    );
  }
  return payload;
}

export async function listConversations(
  fetcher?: typeof fetch,
): Promise<ConversationSummary[]> {
  const response = await request(CONVERSATIONS_PATH, {}, fetcher);
  return parseJson(
    response,
    (value): value is ConversationSummary[] =>
      Array.isArray(value) && value.every(isConversationSummary),
  );
}

export async function createConversation(
  fetcher?: typeof fetch,
): Promise<ConversationSummary> {
  const response = await request(
    CONVERSATIONS_PATH,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    },
    fetcher,
  );
  return parseJson(response, isConversationSummary);
}

export async function getConversation(
  conversationId: string,
  fetcher?: typeof fetch,
): Promise<ConversationDetail> {
  const response = await request(
    `${CONVERSATIONS_PATH}/${conversationId}`,
    {},
    fetcher,
  );
  return parseJson(response, isConversationDetail);
}

export async function deleteConversation(
  conversationId: string,
  fetcher?: typeof fetch,
): Promise<void> {
  await request(
    `${CONVERSATIONS_PATH}/${conversationId}`,
    {
      method: 'DELETE',
    },
    fetcher,
  );
}
