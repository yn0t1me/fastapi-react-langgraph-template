import { ChatComposer, ChatMessageList } from '../features/chat/components';
import { useChat } from '../features/chat/hooks/useChat';

export function App() {
  const { messages, status, error, send, stop } = useChat();
  const isStreaming = status === 'streaming';

  return (
    <main className="min-h-screen bg-slate-50 px-4 py-6 sm:px-6 sm:py-10">
      <section className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-3xl flex-col gap-6">
        <header className="space-y-1">
          <p className="text-sm font-medium text-slate-600">AI template</p>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">
            FastAPI + React + LangGraph
          </h1>
          <p className="text-sm text-slate-600">
            A local, in-memory conversation with streaming responses.
          </p>
        </header>

        {error ? (
          <div
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
          >
            {error.message}
          </div>
        ) : null}

        <ChatMessageList messages={messages} isStreaming={isStreaming} />
        <ChatComposer isStreaming={isStreaming} onSend={send} onStop={stop} />
      </section>
    </main>
  );
}
