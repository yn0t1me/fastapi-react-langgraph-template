import { fireEvent, render, screen } from '@testing-library/react';
import { vi } from 'vitest';
import { App } from './App';
import { useChat } from '../features/chat/hooks/useChat';
import { useAuth } from '../features/auth/useAuth';

vi.mock('../features/chat/hooks/useChat', () => ({
  useChat: vi.fn(),
}));
vi.mock('../features/auth/useAuth', () => ({ useAuth: vi.fn() }));

const mockedUseChat = vi.mocked(useChat);
const mockedUseAuth = vi.mocked(useAuth);
const send = vi.fn<(content: string) => Promise<void>>().mockResolvedValue();
const stop = vi.fn();

function setChatState(overrides: Partial<ReturnType<typeof useChat>> = {}) {
  mockedUseAuth.mockReturnValue({
    status: 'authenticated',
    user: { id: 'user-1', email: 'person@example.com' },
    error: null,
    signIn: vi.fn(),
    signUp: vi.fn(),
    signOut: vi.fn(),
    authenticatedFetch: fetch,
  });
  mockedUseChat.mockReturnValue({
    conversations: [],
    activeConversation: null,
    messages: [],
    status: 'idle',
    error: null,
    create: vi.fn().mockResolvedValue(undefined),
    select: vi.fn().mockResolvedValue(undefined),
    remove: vi.fn().mockResolvedValue(undefined),
    send,
    resume: vi.fn().mockResolvedValue(undefined),
    stop,
    ...overrides,
  });
}

describe('App', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows an empty saved-conversation state', () => {
    setChatState();
    render(<App />);

    expect(
      screen.getByRole('heading', { name: 'Create a conversation' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'New' })).toBeEnabled();
  });

  it('renders messages and sends text from the composer', () => {
    const activeConversation = {
      id: 'conversation-1',
      title: 'Hello',
      created_at: '2026-07-30T00:00:00Z',
      updated_at: '2026-07-30T00:00:00Z',
      messages: [
        {
          id: 'user-1',
          role: 'user' as const,
          content: 'Hello',
          status: 'complete' as const,
          created_at: '2026-07-30T00:00:00Z',
        },
        {
          id: 'assistant-1',
          role: 'assistant' as const,
          content: 'Hi there',
          status: 'complete' as const,
          created_at: '2026-07-30T00:00:01Z',
        },
      ],
    };
    setChatState({
      activeConversation,
      conversations: [activeConversation],
      messages: activeConversation.messages,
    });
    render(<App />);

    expect(screen.getByLabelText('You message')).toHaveTextContent('Hello');
    expect(screen.getByLabelText('Assistant message')).toHaveTextContent(
      'Hi there',
    );

    const textarea = screen.getByRole('textbox', { name: 'Message' });
    fireEvent.change(textarea, { target: { value: 'What is next?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));

    expect(send).toHaveBeenCalledWith('What is next?');
  });

  it('sends on Enter but preserves Shift+Enter as a newline', () => {
    const conversation = {
      id: 'conversation-1',
      title: 'Saved',
      created_at: '',
      updated_at: '',
      messages: [],
    };
    setChatState({
      activeConversation: conversation,
      conversations: [conversation],
    });
    render(<App />);
    const textarea = screen.getByRole('textbox', { name: 'Message' });

    fireEvent.change(textarea, { target: { value: 'First line' } });
    fireEvent.keyDown(textarea, { key: 'Enter' });
    expect(send).toHaveBeenCalledWith('First line');

    fireEvent.change(textarea, { target: { value: 'Second line' } });
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: true });
    expect(send).toHaveBeenCalledTimes(1);
  });

  it('shows Stop while streaming and exposes safe errors', () => {
    const conversation = {
      id: 'conversation-1',
      title: 'Saved',
      created_at: '',
      updated_at: '',
      messages: [],
    };
    setChatState({
      activeConversation: conversation,
      conversations: [conversation],
      status: 'streaming',
      error: { code: 'chat_stream_failed', message: 'Unable to continue.' },
    });
    render(<App />);

    expect(screen.getByRole('alert')).toHaveTextContent('Unable to continue.');
    expect(screen.getByRole('button', { name: 'Stop' })).toBeEnabled();
    expect(screen.getByRole('textbox', { name: 'Message' })).toBeDisabled();
    expect(
      screen.queryByRole('button', { name: 'Send' }),
    ).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Stop' }));
    expect(stop).toHaveBeenCalledOnce();
  });

  it('requires confirmation before permanently deleting a conversation', () => {
    const remove = vi.fn().mockResolvedValue(undefined);
    const conversation = {
      id: 'conversation-1',
      title: 'Saved',
      created_at: '',
      updated_at: '',
      messages: [],
    };
    setChatState({
      activeConversation: conversation,
      conversations: [conversation],
      remove,
    });
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(false);
    render(<App />);

    fireEvent.click(screen.getByRole('button', { name: 'Delete' }));
    expect(confirmSpy).toHaveBeenCalledOnce();
    expect(remove).not.toHaveBeenCalled();
  });
});
