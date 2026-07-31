import { useCallback, useEffect, useState } from 'react';
import {
  authError,
  listSessions,
  revokeOtherSessions,
  revokeSession,
} from '../api/auth';
import type { AuthError, DeviceSession } from '../types';

interface AccountViewProps {
  onBack: () => void;
  authenticatedFetch: typeof fetch;
}

export function AccountView({ onBack, authenticatedFetch }: AccountViewProps) {
  const [sessions, setSessions] = useState<DeviceSession[]>([]);
  const [error, setError] = useState<AuthError | null>(null);
  const load = useCallback(async () => {
    try {
      setSessions(await listSessions(authenticatedFetch));
    } catch (caught) {
      setError(authError(caught));
    }
  }, [authenticatedFetch]);
  useEffect(() => {
    void load();
  }, [load]);
  const revoke = async (familyId: string) => {
    try {
      await revokeSession(familyId, authenticatedFetch);
      await load();
    } catch (caught) {
      setError(authError(caught));
    }
  };
  const revokeOthers = async () => {
    try {
      await revokeOtherSessions(authenticatedFetch);
      await load();
    } catch (caught) {
      setError(authError(caught));
    }
  };
  return (
    <main className="min-h-screen bg-slate-50 p-6">
      <section className="mx-auto max-w-2xl space-y-5">
        <button onClick={onBack} className="text-sm underline">
          Back to chat
        </button>
        <div>
          <h1 className="text-2xl font-semibold">Account</h1>
          <p className="text-sm text-slate-600">
            Manage your signed-in devices.
          </p>
        </div>
        {error ? (
          <p role="alert" className="rounded bg-red-50 p-3 text-red-800">
            {error.message}
          </p>
        ) : null}
        <button
          onClick={() => void revokeOthers()}
          className="rounded border border-red-200 px-3 py-2 text-sm text-red-700"
        >
          Sign out other devices
        </button>
        <ul className="space-y-3">
          {sessions.map((session) => (
            <li
              key={session.family_id}
              className="rounded-xl border bg-white p-4"
            >
              <div className="flex justify-between gap-4">
                <div>
                  <p className="font-medium">
                    {session.is_current
                      ? 'This device'
                      : (session.user_agent ?? 'Unknown device')}
                  </p>
                  <p className="text-sm text-slate-600">
                    Last used {new Date(session.last_used_at).toLocaleString()}
                  </p>
                </div>
                {!session.is_current ? (
                  <button
                    onClick={() => void revoke(session.family_id)}
                    className="text-sm text-red-700 underline"
                  >
                    Revoke
                  </button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
