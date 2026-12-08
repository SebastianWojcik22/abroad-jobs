import Link from 'next/link';
import { PRICE_LABEL, stripeConfigured } from '@/lib/billing';
import { createClient } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';
import { startCheckout } from './actions';

export const dynamic = 'force-dynamic';

const primary =
  'flex h-14 w-full items-center justify-center rounded-2xl bg-accent text-lg font-bold text-white shadow-[0_6px_20px_-6px] shadow-accent/60 transition-transform active:scale-[0.98] dark:text-black';

export default async function BuyPage({ searchParams }: { searchParams: Promise<{ soon?: string }> }) {
  const sp = await searchParams;
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  const ready = stripeConfigured();
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col px-4 pt-[max(1.25rem,env(safe-area-inset-top))] pb-10">
      <Link href="/" className="flex h-11 items-center self-start text-sm font-medium text-accent">
        {t('buy.back')}
      </Link>
      <div className="my-auto py-6">
        <h1 className="text-[1.75rem] leading-tight font-extrabold tracking-tight">{t('buy.title')}</h1>
        <section className="mt-5 rounded-3xl border border-border bg-card p-5 shadow-[0_1px_2px_rgba(0,0,0,0.04)]">
          <p className="text-4xl font-extrabold tracking-tight text-accent tabular-nums">{PRICE_LABEL}</p>
          <p className="mt-1 text-sm text-muted">{t('buy.perMonth')}</p>
          <ul className="mt-5 space-y-3">
            {[1, 2, 3, 4, 5].map((n) => (
              <li key={n} className="flex gap-3 text-[0.9375rem] leading-snug">
                <span
                  aria-hidden
                  className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-accent-soft text-xs font-bold text-accent"
                >
                  ✓
                </span>
                {t(`buy.f${n}`)}
              </li>
            ))}
          </ul>
          <div className="mt-6">
            {!ready || sp.soon ? (
              <p className="rounded-2xl bg-accent-soft p-4 text-sm leading-relaxed">{t('buy.soon')}</p>
            ) : !user ? (
              <>
                <p className="mb-3 text-sm text-muted">{t('buy.loginFirst')}</p>
                <Link href="/login?next=/kup" className={primary}>
                  {t('login.submit')}
                </Link>
              </>
            ) : (
              <form action={startCheckout}>
                <button className={primary}>{t('buy.go')}</button>
              </form>
            )}
          </div>
        </section>
        <p className="mt-4 text-xs leading-relaxed text-muted">
          {t('buy.legal')}{' '}
          <Link href="/regulamin" className="underline underline-offset-2">
            Regulamin
          </Link>
        </p>
      </div>
    </main>
  );
}
