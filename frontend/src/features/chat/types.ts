export type ChatRole = 'user' | 'assistant';

export type ChatMessageStatus = 'complete' | 'streaming';

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  status: ChatMessageStatus;
}

export interface ChatRequestMessage {
  role: ChatRole;
  content: string;
}

export interface ChatRequest {
  messages: ChatRequestMessage[];
}

export interface TokenEventPayload {
  text: string;
}

export interface ErrorEventPayload {
  code: string;
  message: string;
}

export interface DoneEventPayload {
  readonly [key: string]: never;
}

export type ChatStreamEvent =
  | { event: 'token'; data: TokenEventPayload }
  | { event: 'error'; data: ErrorEventPayload }
  | { event: 'done'; data: DoneEventPayload };
