import type { AuthError, AuthUser, DeviceSession } from '../types';

const AUTH_PATH = '/api/v1/auth';
const CSRF_COOKIE_NAME = 'template_csrf_token';
const GENERIC_ERROR: AuthError = {
  code: 'authentication_failed',
  message: 'Unable to complete that request right now.',
};

export class AuthClientError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status = 0) {
    super(message);
    this.name = 'AuthClientError';
    this.code = code;
    this.status = status;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isSafeError(value: unknown): value is AuthError {
  return (
    isRecord(value) &&
    typeof value.code === 'string' &&
    typeof value.message === 'string' &&
    value.code.length > 0 &&
    value.message.length > 0
  );
}

function isAuthUser(value: unknown): value is AuthUser {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    typeof value.email === 'string'
  );
}

function isDeviceSession(value: unknown): value is DeviceSession {
  return (
    isRecord(value) &&
    typeof value.family_id === 'string' &&
    (typeof value.user_agent === 'string' || value.user_agent === null) &&
    typeof value.created_at === 'string' &&
    typeof value.last_used_at === 'string' &&
    typeof value.idle_expires_at === 'string' &&
    typeof value.absolute_expires_at === 'string' &&
    typeof value.is_current === 'boolean'
  );
}

function csrfToken(): string | null {
  const prefix = `${CSRF_COOKIE_NAME}=`;
  const entry = document.cookie
    .split('; ')
    .find((value) => value.startsWith(prefix));
  return entry === undefined
    ? null
    : decodeURIComponent(entry.slice(prefix.length));
}

async function errorFor(response: Response): Promise<AuthError> {
  try {
    const body: unknown = await response.json();
    if (isSafeError(body)) return body;
  } catch {
    // Only a documented safe error envelope reaches application state.
  }
  return GENERIC_ERROR;
}

async function request(
  path: string,
  options: RequestInit = {},
  fetcher: typeof fetch = fetch,
): Promise<Response> {
  const method = options.method?.toUpperCase() ?? 'GET';
  const token = method === 'GET' ? null : csrfToken();
  const response = await fetcher(path, {
    ...options,
    credentials: 'include',
    headers: {
      ...options.headers,
      ...(token === null ? {} : { 'X-CSRF-Token': token }),
    },
  });
  if (!response.ok) {
    const error = await errorFor(response);
    throw new AuthClientError(error.code, error.message, response.status);
  }
  return response;
}

async function json<T>(
  response: Response,
  guard: (value: unknown) => value is T,
): Promise<T> {
  let value: unknown;
  try {
    value = await response.json();
  } catch {
    throw new AuthClientError('malformed_response', GENERIC_ERROR.message);
  }
  if (!guard(value))
    throw new AuthClientError('malformed_response', GENERIC_ERROR.message);
  return value;
}

function credentials(email: string, password: string): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  };
}

export async function register(
  email: string,
  password: string,
): Promise<AuthUser> {
  return json(
    await request(`${AUTH_PATH}/register`, credentials(email, password)),
    isAuthUser,
  );
}

export async function login(
  email: string,
  password: string,
): Promise<AuthUser> {
  return json(
    await request(`${AUTH_PATH}/login`, credentials(email, password)),
    isAuthUser,
  );
}

export async function getCurrentUser(): Promise<AuthUser> {
  return json(await request(`${AUTH_PATH}/me`), isAuthUser);
}

export async function refresh(): Promise<AuthUser> {
  return json(
    await request(`${AUTH_PATH}/refresh`, { method: 'POST' }),
    isAuthUser,
  );
}

export async function logout(): Promise<void> {
  await request(`${AUTH_PATH}/logout`, { method: 'POST' });
}

export async function listSessions(
  fetcher?: typeof fetch,
): Promise<DeviceSession[]> {
  return json(
    await request(`${AUTH_PATH}/sessions`, {}, fetcher),
    (value): value is DeviceSession[] =>
      Array.isArray(value) && value.every(isDeviceSession),
  );
}

export async function revokeSession(
  familyId: string,
  fetcher?: typeof fetch,
): Promise<void> {
  await request(
    `${AUTH_PATH}/sessions/${familyId}`,
    { method: 'DELETE' },
    fetcher,
  );
}

export async function revokeOtherSessions(
  fetcher?: typeof fetch,
): Promise<void> {
  await request(
    `${AUTH_PATH}/sessions/revoke-others`,
    { method: 'POST' },
    fetcher,
  );
}

export function authError(caught: unknown): AuthError {
  return caught instanceof AuthClientError
    ? { code: caught.code, message: caught.message }
    : GENERIC_ERROR;
}

export function csrfHeader(): Record<string, string> {
  const token = csrfToken();
  return token === null ? {} : { 'X-CSRF-Token': token };
}
