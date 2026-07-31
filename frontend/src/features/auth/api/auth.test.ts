import { afterEach, describe, expect, it, vi } from 'vitest';
import { login, revokeSession } from './auth';

afterEach(() => vi.unstubAllGlobals());

describe('auth transport', () => {
  it('uses credentials and the readable CSRF cookie for unsafe requests', async () => {
    Object.defineProperty(document, 'cookie', {
      configurable: true,
      value: 'template_csrf_token=safe-value',
    });
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({ id: 'user-1', email: 'person@example.com' }),
        ),
      );
    vi.stubGlobal('fetch', fetchMock);

    await login('person@example.com', 'long-enough-password');
    await revokeSession('family-1');

    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({
      credentials: 'include',
      headers: { 'X-CSRF-Token': 'safe-value' },
    });
    expect(fetchMock.mock.calls[1]?.[1]).toMatchObject({
      credentials: 'include',
      method: 'DELETE',
      headers: { 'X-CSRF-Token': 'safe-value' },
    });
  });
});
