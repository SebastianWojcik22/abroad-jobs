'use client';
import { useState } from 'react';
import { createClient } from '@/lib/supabase/client';
import { t } from '@/lib/i18n';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'error'>('idle');
  const [error, setError] = useState('');

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setState('sending');
    const { error } = await createClient().auth.signInWithOtp({
      email: email.trim().toLowerCase(),
      options: { emailRedirectTo: `${window.location.origin}/auth/callback` },
    });
    if (error) {
      setError(error.message);
      setState('error');
    } else setState('sent');
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-5 pb-[env(safe-area-inset-bottom)]">
      <h1 className="mb-6 text-2xl font-semibold">{t('login.title')}</h1>
      {state === 'sent' ? (
        <p className="rounded-2xl bg-card p-5 text-base shadow-sm">{t('login.sent', { email })}</p>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-3">
          <label className="text-sm text-muted" htmlFor="email">
            {t('login.email')}
          </label>
          <input
            id="email"
            type="email"
            inputMode="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="h-14 rounded-2xl border border-border bg-card px-4 text-lg outline-none focus:border-accent"
          />
          <button
            type="submit"
            disabled={state === 'sending'}
            className="h-14 rounded-2xl bg-accent text-lg font-semibold text-white active:scale-[0.98] disabled:opacity-60 dark:text-black"
          >
            {t('login.submit')}
          </button>
          {state === 'error' && <p className="text-sm text-red-600">{t('login.error', { message: error })}</p>}
        </form>
      )}
    </main>
  );
}
