import type { ChatMessage as ChatMessageType } from '../types';
import { ChatMessage } from './ChatMessage';

interface ChatMessageListProps {
  messages: ChatMessageType[];
  isStreaming: boolean;
  onResume: () => void;
}

export function ChatMessageList({
  messages,
  isStreaming,
  onResume,
}: ChatMessageListProps) {
  if (messages.length === 0) {
    return (
      <div className="flex min-h-64 flex-1 items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white/70 p-8 text-center">
        <div className="max-w-sm space-y-2">
          <h2 className="text-lg font-semibold text-slate-900">Start a chat</h2>
          <p className="text-sm leading-6 text-slate-600">
            Ask a question to try the FastAPI, LangGraph, and streaming chat
            template.
          </p>
        </div>
      </div>
    );
  }

  return (
    <section aria-label="Chat messages" className="flex flex-1 flex-col gap-5">
      {messages.map((message) => (
        <ChatMessage
          key={message.id}
          message={message}
          onResume={
            message === messages.at(-1) && message.status === 'interrupted'
              ? onResume
              : undefined
          }
        />
      ))}
      <p aria-live="polite" className="sr-only">
        {isStreaming ? 'Assistant is generating a response.' : ''}
      </p>
    </section>
  );
}
