import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import {
  authError,
  AuthClientError,
  getCurrentUser,
  login,
  refresh,
  register,
  logout,
} from './api/auth';
import type { AuthError, AuthUser } from './types';
import { AuthContext } from './authContext';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<
    'loading' | 'authenticated' | 'unauthenticated'
  >('loading');
  const [user, setUser] = useState<AuthUser | null>(null);
  const [error, setError] = useState<AuthError | null>(null);
  const refreshRef = useRef<Promise<AuthUser> | null>(null);

  const refreshOnce = useCallback(() => {
    if (refreshRef.current === null) {
      refreshRef.current = refresh().finally(() => {
        refreshRef.current = null;
      });
    }
    return refreshRef.current;
  }, []);
  const endSession = useCallback((message?: AuthError) => {
    setUser(null);
    setStatus('unauthenticated');
    setError(
      message ?? {
        code: 'session_ended',
        message: 'Your session has ended. Please sign in again.',
      },
    );
  }, []);
  const restore = useCallback(async () => {
    try {
      setUser(await getCurrentUser());
      setStatus('authenticated');
    } catch (caught) {
      if (caught instanceof AuthClientError && caught.status === 401) {
        try {
          setUser(await refreshOnce());
          setStatus('authenticated');
          return;
        } catch {
          // The refresh session is absent, expired, revoked, or replayed.
        }
      }
      endSession(undefined);
    }
  }, [endSession, refreshOnce]);
  useEffect(() => {
    void restore();
  }, [restore]);

  const authenticate = useCallback(
    async (
      action: (email: string, password: string) => Promise<AuthUser>,
      email: string,
      password: string,
    ) => {
      setError(null);
      try {
        setUser(await action(email, password));
        setStatus('authenticated');
        return true;
      } catch (caught) {
        setError(authError(caught));
        return false;
      }
    },
    [],
  );
  const signIn = useCallback(
    (email: string, password: string) => authenticate(login, email, password),
    [authenticate],
  );
  const signUp = useCallback(
    (email: string, password: string) =>
      authenticate(register, email, password),
    [authenticate],
  );
  const signOut = useCallback(async () => {
    try {
      await logout();
    } catch {
      /* expired cookies are already unusable */
    }
    endSession({ code: 'signed_out', message: 'You have signed out.' });
  }, [endSession]);
  const authenticatedFetch = useCallback(
    async (input: RequestInfo | URL, init?: RequestInit) => {
      const send = () => fetch(input, { ...init, credentials: 'include' });
      let response = await send();
      if (response.status !== 401) return response;
      try {
        await refreshOnce();
      } catch {
        endSession();
        return response;
      }
      response = await send();
      if (response.status === 401) endSession();
      return response;
    },
    [endSession, refreshOnce],
  );
  return (
    <AuthContext.Provider
      value={{
        status,
        user,
        error,
        signIn,
        signUp,
        signOut,
        authenticatedFetch,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
