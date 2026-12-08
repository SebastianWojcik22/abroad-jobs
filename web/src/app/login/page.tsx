'use client';
import { Suspense, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { createClient } from '@/lib/supabase/client';
import { t } from '@/lib/i18n';

type Step = 'email' | 'code';

const input =
  'h-14 rounded-2xl border border-border bg-card px-4 text-lg outline-none focus:border-accent';
const primary =
  'h-14 rounded-2xl bg-accent text-lg font-semibold text-white active:scale-[0.98] disabled:opacity-60 dark:text-black';

function LoginForm() {
  const router = useRouter();
  const next = useSearchParams().get('next');
  const nextQs = next ? `?next=${encodeURIComponent(next)}` : '';
  const [step, setStep] = useState<Step>('email');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function sendCode(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    const { error } = await createClient().auth.signInWithOtp({
      email: email.trim().toLowerCase(),
      options: { emailRedirectTo: `${window.location.origin}/auth/callback${nextQs}` },
    });
    setBusy(false);
    if (error) {
      setError(/rate limit/i.test(error.message) ? t('login.rateLimit') : t('login.error', { message: error.message }));
      return;
    }
    setStep('code');
  }

  async function verify(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    const { error } = await createClient().auth.verifyOtp({
      email: email.trim().toLowerCase(),
      token: code.trim(),
      type: 'email',
    });
    setBusy(false);
    if (error) {
      setError(t('login.codeError', { message: error.message }));
      return;
    }
    router.replace(`/start${nextQs}`);
    router.refresh();
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-5 pb-[env(safe-area-inset-bottom)]">
      <h1 className="mb-6 text-2xl font-semibold">{t('login.title')}</h1>

      {step === 'email' ? (
        <form onSubmit={sendCode} className="flex flex-col gap-3">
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
            className={input}
          />
          <button type="submit" disabled={busy} className={primary}>
            {t('login.submit')}
          </button>
        </form>
      ) : (
        <form onSubmit={verify} className="flex flex-col gap-3">
          <p className="rounded-2xl bg-card p-4 text-base">{t('login.sent', { email })}</p>
          <label className="text-sm text-muted" htmlFor="code">
            {t('login.code')}
          </label>
          <input
            id="code"
            inputMode="numeric"
            autoComplete="one-time-code"
            pattern="[0-9]{6,10}"
            maxLength={10}
            required
            autoFocus
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
            className={`${input} text-center text-2xl tracking-[0.4em]`}
          />
          <button type="submit" disabled={busy || code.length < 6} className={primary}>
            {t('login.verify')}
          </button>
          <button type="button" onClick={() => setStep('email')} className="h-12 text-sm text-muted">
            {t('login.changeEmail')}
          </button>
        </form>
      )}

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
