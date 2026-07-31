import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { AccountView } from './AccountView';

afterEach(() => vi.unstubAllGlobals());

it('lists sessions and revokes a non-current device', async () => {
  Object.defineProperty(document, 'cookie', {
    configurable: true,
    value: 'template_csrf_token=safe-value',
  });
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(
      new Response(
        JSON.stringify([
          {
            family_id: 'current',
            user_agent: 'Current browser',
            created_at: '2026-01-01T00:00:00Z',
            last_used_at: '2026-01-02T00:00:00Z',
            idle_expires_at: '2026-01-03T00:00:00Z',
            absolute_expires_at: '2026-02-01T00:00:00Z',
            is_current: true,
          },
          {
            family_id: 'other',
            user_agent: 'Other browser',
            created_at: '2026-01-01T00:00:00Z',
            last_used_at: '2026-01-02T00:00:00Z',
            idle_expires_at: '2026-01-03T00:00:00Z',
            absolute_expires_at: '2026-02-01T00:00:00Z',
            is_current: false,
          },
        ]),
      ),
    )
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockResolvedValueOnce(new Response(JSON.stringify([])));
  vi.stubGlobal('fetch', fetchMock);
  render(<AccountView onBack={vi.fn()} authenticatedFetch={fetch} />);
  await screen.findByText('Other browser');
  fireEvent.click(screen.getByRole('button', { name: 'Revoke' }));
  await waitFor(() =>
    expect(fetchMock.mock.calls[1]?.[0]).toBe('/api/v1/auth/sessions/other'),
  );
  expect(fetchMock.mock.calls[1]?.[1]).toMatchObject({
    method: 'DELETE',
    credentials: 'include',
  });
});

it('uses the application authenticated transport for protected device calls', async () => {
  const authenticatedFetch = vi
    .fn()
    .mockResolvedValue(new Response(JSON.stringify([])));
  render(
    <AccountView onBack={vi.fn()} authenticatedFetch={authenticatedFetch} />,
  );
  await waitFor(() =>
    expect(authenticatedFetch).toHaveBeenCalledWith(
      '/api/v1/auth/sessions',
      expect.any(Object),
    ),
  );
});
