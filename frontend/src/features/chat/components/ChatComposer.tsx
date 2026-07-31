import { useState, type FormEvent, type KeyboardEvent } from 'react';

interface ChatComposerProps {
  isStreaming: boolean;
  onSend: (content: string) => Promise<void>;
  onStop: () => void;
}

export function ChatComposer({
  isStreaming,
  onSend,
  onStop,
}: ChatComposerProps) {
  const [content, setContent] = useState('');
  const canSend = content.trim().length > 0 && !isStreaming;

  const submit = async () => {
    if (!canSend) {
      return;
    }

    const sentContent = content;
    setContent('');
    await onSend(sentContent);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void submit();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      void submit();
    }
  };

  return (
    <form
      aria-label="Chat composer"
      className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm"
      onSubmit={handleSubmit}
    >
      <label className="sr-only" htmlFor="chat-message">
        Message
      </label>
      <textarea
        id="chat-message"
        name="message"
        rows={3}
        value={content}
        onChange={(event) => setContent(event.target.value)}
        onKeyDown={handleKeyDown}
        disabled={isStreaming}
        placeholder="Ask anything..."
        className="block w-full resize-none rounded-xl border-0 bg-transparent px-3 py-2 text-sm leading-6 text-slate-900 outline-none placeholder:text-slate-400 focus:ring-2 focus:ring-slate-900/20 disabled:cursor-not-allowed disabled:opacity-60"
      />
      <div className="mt-2 flex items-center justify-between gap-3 px-1">
        <p className="text-xs text-slate-500">
          Enter to send, Shift+Enter for a new line
        </p>
        {isStreaming ? (
          <button
            type="button"
            onClick={onStop}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
          >
            Stop
          </button>
        ) : (
          <button
            type="submit"
            disabled={!canSend}
            className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Send
          </button>
        )}
      </div>
    </form>
  );
}
