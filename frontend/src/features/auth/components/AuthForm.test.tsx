import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { AuthForm } from './AuthForm';

it('submits local credentials and switches authentication mode', async () => {
  const submit = vi.fn().mockResolvedValue(true);
  const toggle = vi.fn();
  render(<AuthForm mode="login" onSubmit={submit} onToggle={toggle} />);
  fireEvent.change(screen.getByLabelText('Email'), {
    target: { value: 'person@example.com' },
  });
  fireEvent.change(screen.getByLabelText('Password'), {
    target: { value: 'long-enough-password' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
  await waitFor(() =>
    expect(submit).toHaveBeenCalledWith(
      'person@example.com',
      'long-enough-password',
    ),
  );
  fireEvent.click(
    screen.getByRole('button', { name: 'Need an account? Register' }),
  );
  expect(toggle).toHaveBeenCalledOnce();
});
