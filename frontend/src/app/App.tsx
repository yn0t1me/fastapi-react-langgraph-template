import { ChatComposer, ChatMessageList } from '../features/chat/components';
import { useChat } from '../features/chat/hooks/useChat';
import { useState } from 'react';
import { AccountView } from '../features/auth/components/AccountView';
import { AuthForm } from '../features/auth/components/AuthForm';
import { useAuth } from '../features/auth/useAuth';

export function App() {
  const auth = useAuth();
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [view, setView] = useState<'chat' | 'account'>('chat');
  if (auth.status === 'loading') {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-600">
        Restoring your session...
      </main>
    );
  }
  if (auth.status === 'unauthenticated') {
    return (
      <>
        <AuthForm
          mode={authMode}
          onSubmit={authMode === 'login' ? auth.signIn : auth.signUp}
          onToggle={() =>
            setAuthMode((mode) => (mode === 'login' ? 'register' : 'login'))
          }
        />
        {auth.error ? (
          <p
            role="alert"
            className="fixed bottom-4 left-1/2 -translate-x-1/2 rounded bg-red-50 px-4 py-3 text-sm text-red-800"
          >
            {auth.error.message}
          </p>
        ) : null}
      </>
    );
  }
  if (view === 'account') {
    return (
      <AccountView
        onBack={() => setView('chat')}
        authenticatedFetch={auth.authenticatedFetch}
      />
    );
  }
  return (
    <ChatApp
      onAccount={() => setView('account')}
      onLogout={() => void auth.signOut()}
      email={auth.user?.email ?? ''}
      authenticatedFetch={auth.authenticatedFetch}
    />
  );
}

interface ChatAppProps {
  email: string;
  onAccount: () => void;
  onLogout: () => void;
  authenticatedFetch: typeof fetch;
}
function ChatApp({
  email,
  onAccount,
  onLogout,
  authenticatedFetch,
}: ChatAppProps) {
  const {
    conversations,
    activeConversation,
    messages,
    status,
    error,
    create,
    select,
    remove,
    send,
    resume,
    stop,
  } = useChat(authenticatedFetch);
  const isStreaming = status === 'streaming';
  const isLoading = status === 'loading';
  const canDelete = activeConversation !== null && !isStreaming && !isLoading;

  const confirmDelete = () => {
    if (
      window.confirm(
        'Delete this conversation permanently? Its messages and checkpoints cannot be restored.',
      )
    ) {
      void remove();
    }
  };

  return (
    <main className="min-h-screen bg-slate-50 px-4 py-6 sm:px-6 sm:py-10">
      <section className="mx-auto grid min-h-[calc(100vh-3rem)] max-w-6xl gap-6 lg:grid-cols-[16rem_minmax(0,1fr)]">
        <aside className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="mb-4 flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-slate-900">
              Conversations
            </h2>
            <button
              type="button"
              onClick={() => void create()}
              disabled={isStreaming || isLoading}
              className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white disabled:cursor-not-allowed disabled:opacity-50"
            >
              New
            </button>
          </div>
          {conversations.length === 0 ? (
            <p className="text-sm text-slate-500">
              No saved conversations yet.
            </p>
          ) : (
            <ul className="space-y-1" aria-label="Conversations">
              {conversations.map((conversation) => (
                <li key={conversation.id}>
                  <button
                    type="button"
                    onClick={() => void select(conversation.id)}
                    disabled={isStreaming || isLoading}
                    aria-current={
                      conversation.id === activeConversation?.id
                        ? 'page'
                        : undefined
                    }
                    className="w-full truncate rounded-lg px-3 py-2 text-left text-sm text-slate-700 hover:bg-slate-100 aria-[current=page]:bg-slate-200 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {conversation.title}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <div className="mt-6 border-t border-slate-200 pt-4">
            <p className="truncate text-sm text-slate-600">{email}</p>
            <div className="mt-2 flex gap-3">
              <button
                type="button"
                onClick={onAccount}
                className="text-sm underline"
              >
                Account
              </button>
              <button
                type="button"
                onClick={onLogout}
                className="text-sm underline"
              >
                Sign out
              </button>
            </div>
          </div>
        </aside>
        <div className="flex min-w-0 flex-col gap-6">
          <header className="space-y-1">
            <p className="text-sm font-medium text-slate-600">AI template</p>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">
              FastAPI + React + LangGraph
            </h1>
            <p className="text-sm text-slate-600">
              Durable local conversations with checkpoint-backed streaming
              responses.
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

          {activeConversation ? (
            <div className="flex items-center justify-between gap-3">
              <p className="truncate text-sm font-medium text-slate-700">
                {activeConversation.title}
              </p>
              <button
                type="button"
                onClick={confirmDelete}
                disabled={!canDelete}
                className="rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Delete
              </button>
            </div>
          ) : null}

          {activeConversation ? (
            <>
              <ChatMessageList
                messages={messages}
                isStreaming={isStreaming}
                onResume={() => void resume()}
              />
              <ChatComposer
                isStreaming={isStreaming || isLoading}
                onSend={send}
                onStop={stop}
              />
            </>
          ) : (
            <div className="flex min-h-64 flex-1 items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white/70 p-8 text-center">
              <div className="max-w-sm space-y-2">
                <h2 className="text-lg font-semibold text-slate-900">
                  Create a conversation
                </h2>
                <p className="text-sm leading-6 text-slate-600">
                  Start a new saved conversation to use streaming chat.
                </p>
              </div>
            </div>
          )}
        </div>
      </section>
    </main>
  );
}
