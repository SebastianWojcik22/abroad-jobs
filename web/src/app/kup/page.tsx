import Link from 'next/link';
import { PRICE_LABEL, stripeConfigured } from '@/lib/billing';
import { createClient } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';
import { startCheckout } from './actions';

export const dynamic = 'force-dynamic';

export default async function BuyPage({ searchParams }: { searchParams: Promise<{ soon?: string }> }) {
  const sp = await searchParams;
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  const ready = stripeConfigured();
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-5 py-10">
      <Link href="/" className="mb-6 text-sm text-accent">
        ← Oferty
      </Link>
      <h1 className="text-2xl font-extrabold">{t('buy.title')}</h1>
      <p className="mt-2 text-3xl font-bold text-accent">{t('buy.price', { price: PRICE_LABEL })}</p>
      <p className="mt-3 text-sm text-muted">{t('buy.points')}</p>
      {!ready || sp.soon ? (
        <p className="mt-6 rounded-2xl border border-border bg-card p-4">{t('buy.soon')}</p>
      ) : !user ? (
        <>
          <p className="mt-6 text-sm">{t('buy.loginFirst')}</p>
          <Link
            href="/login?next=/kup"
            className="mt-3 flex h-14 items-center justify-center rounded-2xl bg-accent text-lg font-bold text-white dark:text-black"
          >
            {t('login.submit')}
          </Link>
        </>
      ) : (
        <form action={startCheckout} className="mt-6">
          <button className="h-14 w-full rounded-2xl bg-accent text-lg font-bold text-white active:scale-[0.98] dark:text-black">
            {t('buy.go')}
          </button>
        </form>
      )}
      <p className="mt-4 text-xs text-muted">
        {t('buy.legal')}{' '}
        <Link href="/regulamin" className="underline">
          Regulamin
        </Link>
      </p>
    </main>
  );
}
