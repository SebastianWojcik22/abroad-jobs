'use client';
import { useState, useSyncExternalStore } from 'react';
import { useRouter } from 'next/navigation';
import { createClient } from '@/lib/supabase/client';
import { t } from '@/lib/i18n';

const KEY = 'team-email';
const noop = () => () => {};
const readSaved = () => {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
};
const input =
  'h-14 w-full rounded-2xl border border-border bg-card px-4 text-lg outline-none focus:border-accent focus:ring-4 focus:ring-accent/15';

/** Logowanie zespołu samym PIN-em (PIN = hasło konta, ustawiane w panelu: Ustawienia, tylko właściciel).
 * E-mail zapamiętany na tym urządzeniu. Konto spoza zespołu jest od razu wylogowywane. */
export default function TeamLogin() {
  const router = useRouter();
  const saved = useSyncExternalStore(noop, readSaved, () => null);
  const [forget, setForget] = useState(false);
  const known = !!saved && !forget;
  const [email, setEmail] = useState('');
  const [pin, setPin] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    const supabase = createClient();
    const addr = (known && saved ? saved : email).trim().toLowerCase();
    const { error } = await supabase.auth.signInWithPassword({ email: addr, password: pin });
    if (error) {
      setBusy(false);
      setPin('');
      setError(t('team.error'));
      return;
    }
    const { data: staff } = await supabase.rpc('is_staff');
    if (!staff) {
      await supabase.auth.signOut();
      setBusy(false);
      setError(t('team.notStaff'));
      return;
    }
    try {
      localStorage.setItem(KEY, addr);
    } catch {}
    router.replace('/oferty');
    router.refresh();
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center px-5">
      <h1 className="mb-6 text-2xl font-extrabold">{t('team.title')}</h1>
      <form onSubmit={submit} className="flex flex-col gap-3">
        {!known && (
          <>
            <label htmlFor="email" className="text-sm text-muted">
              {t('team.email')}
            </label>
            <input
              id="email"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={input}
            />
          </>
        )}
        <label htmlFor="pin" className="text-sm text-muted">
          {t('team.pin')}
        </label>
        <input
          id="pin"
          type="password"
          inputMode="numeric"
          autoComplete="current-password"
          autoFocus
          required
          maxLength={12}
          value={pin}
          onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))}
          className={`${input} text-center text-3xl tracking-[0.5em]`}
        />
        <button
          disabled={busy || pin.length < 6}
          className="h-14 rounded-2xl bg-accent text-lg font-bold text-white disabled:opacity-50 dark:text-black"
        >
          {t('team.submit')}
        </button>
        {known && (
          <button type="button" onClick={() => setForget(true)} className="h-10 text-sm text-muted">
            {t('team.otherEmail')}
          </button>
        )}
        {error && (
          <p role="alert" className="rounded-2xl bg-red-50 p-3 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
            {error}
          </p>
        )}
      </form>
    </main>
  );
}
