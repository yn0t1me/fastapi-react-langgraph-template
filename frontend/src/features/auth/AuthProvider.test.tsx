import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { AuthProvider } from './AuthProvider';
import { useAuth } from './useAuth';

function Consumer() {
  const auth = useAuth();
  return (
    <>
      <p>{auth.status}</p>
      <button
        onClick={() =>
          void Promise.all([
            auth.authenticatedFetch('/api/v1/conversations'),
            auth.authenticatedFetch('/api/v1/conversations'),
          ])
        }
      >
        Request
      </button>
    </>
  );
}

afterEach(() => vi.unstubAllGlobals());

it('coordinates concurrent protected 401 responses through one refresh request', async () => {
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          code: 'http_error',
          message: 'Authentication is required.',
        }),
        { status: 401 },
      ),
    )
    .mockResolvedValueOnce(
      new Response(
        JSON.stringify({ id: 'user-1', email: 'person@example.com' }),
      ),
    )
    .mockResolvedValueOnce(new Response(null, { status: 401 }))
    .mockResolvedValueOnce(new Response(null, { status: 401 }))
    .mockResolvedValueOnce(
      new Response(
        JSON.stringify({ id: 'user-1', email: 'person@example.com' }),
      ),
    )
    .mockResolvedValue(new Response(JSON.stringify([])));
  vi.stubGlobal('fetch', fetchMock);
  render(
    <AuthProvider>
      <Consumer />
    </AuthProvider>,
  );
  await screen.findByText('authenticated');
  fireEvent.click(screen.getByRole('button', { name: 'Request' }));
  await waitFor(() =>
    expect(
      fetchMock.mock.calls.filter(([path]) => path === '/api/v1/auth/refresh'),
    ).toHaveLength(2),
  );
});
