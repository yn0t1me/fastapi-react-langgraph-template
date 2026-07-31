import type { ChatMessage as ChatMessageType } from '../types';
import { cn } from '../../../shared/lib/cn';

interface ChatMessageProps {
  message: ChatMessageType;
  onResume?: () => void;
}

export function ChatMessage({ message, onResume }: ChatMessageProps) {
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
        {message.status === 'interrupted' ? (
          <div className="mt-3 flex items-center gap-3">
            <span className="text-xs font-medium text-amber-700">
              Interrupted
            </span>
            {onResume ? (
              <button
                type="button"
                onClick={onResume}
                className="rounded-md border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                Resume
              </button>
            ) : null}
          </div>
        ) : null}
      </div>
    </article>
  );
}
