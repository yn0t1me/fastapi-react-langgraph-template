import { useState, type FormEvent } from 'react';

interface AuthFormProps {
  mode: 'login' | 'register';
  onSubmit: (email: string, password: string) => Promise<boolean>;
  onToggle: () => void;
}
export function AuthForm({ mode, onSubmit, onToggle }: AuthFormProps) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    try {
      await onSubmit(email, password);
    } finally {
      setSubmitting(false);
    }
  };
  const isLogin = mode === 'login';
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 p-4">
      <form
        onSubmit={submit}
        className="w-full max-w-sm space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <div>
          <p className="text-sm font-medium text-slate-600">AI template</p>
          <h1 className="text-2xl font-semibold text-slate-950">
            {isLogin ? 'Sign in' : 'Create an account'}
          </h1>
        </div>
        <label className="block text-sm font-medium text-slate-700">
          Email
          <input
            required
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2"
          />
        </label>
        <label className="block text-sm font-medium text-slate-700">
          Password
          <input
            required
            minLength={12}
            maxLength={128}
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2"
          />
        </label>
        <button
          disabled={submitting}
          className="w-full rounded-lg bg-slate-900 px-3 py-2 font-medium text-white disabled:opacity-50"
        >
          {submitting
            ? 'Please wait...'
            : isLogin
              ? 'Sign in'
              : 'Create account'}
        </button>
        <button
          type="button"
          onClick={onToggle}
          className="w-full text-sm text-slate-700 underline"
        >
          {isLogin
            ? 'Need an account? Register'
            : 'Already have an account? Sign in'}
        </button>
      </form>
    </main>
  );
}
