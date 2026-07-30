import type { ChatMessage as ChatMessageType } from '../types';
import { cn } from '../../../shared/lib/cn';

interface ChatMessageProps {
  message: ChatMessageType;
}

export function ChatMessage({ message }: ChatMessageProps) {
  const isUser = message.role === 'user';
  const label = isUser ? 'You' : 'Assistant';
  const content =
    message.content || (message.status === 'streaming' ? 'Thinking...' : '');

  return (
    <article
      aria-label={`${label} message`}
      className={cn('flex gap-3', isUser && 'justify-end')}
    >
      <div
        className={cn(
          'max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-6 shadow-sm sm:max-w-[75%]',
          isUser
            ? 'rounded-br-md bg-slate-900 text-white'
            : 'rounded-bl-md border border-slate-200 bg-white text-slate-800',
        )}
      >
        <p className="mb-1 text-xs font-semibold uppercase tracking-wide opacity-70">
          {label}
        </p>
        <p className="whitespace-pre-wrap break-words">{content}</p>
      </div>
    </article>
  );
}
