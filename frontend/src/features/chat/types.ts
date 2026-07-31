export type ChatRole = 'user' | 'assistant';

export type ChatMessageStatus = 'complete' | 'streaming' | 'interrupted';

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  status: ChatMessageStatus;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[];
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
