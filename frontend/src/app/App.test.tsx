import { fireEvent, render, screen } from '@testing-library/react';
import { vi } from 'vitest';
import { App } from './App';
import { useChat } from '../features/chat/hooks/useChat';

vi.mock('../features/chat/hooks/useChat', () => ({
  useChat: vi.fn(),
}));

const mockedUseChat = vi.mocked(useChat);
const send = vi.fn<(content: string) => Promise<void>>().mockResolvedValue();
const stop = vi.fn();

function setChatState(overrides: Partial<ReturnType<typeof useChat>> = {}) {
  mockedUseChat.mockReturnValue({
    messages: [],
    status: 'idle',
    error: null,
    send,
    stop,
    ...overrides,
  });
}

describe('App', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows an empty chat state and disables blank messages', () => {
    setChatState();
    render(<App />);

    expect(
      screen.getByRole('heading', { name: 'Start a chat' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
  });

  it('renders messages and sends text from the composer', () => {
    setChatState({
      messages: [
        { id: 'user-1', role: 'user', content: 'Hello', status: 'complete' },
        {
          id: 'assistant-1',
          role: 'assistant',
          content: 'Hi there',
          status: 'complete',
        },
      ],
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
    setChatState();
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
    setChatState({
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
});
