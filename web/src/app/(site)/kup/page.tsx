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
  const [amount, per] = PRICE_LABEL.split('/');
  return (
    <main className="wrap s-buy" id="top">
      <Link href="/" className="s-back">
        {t('buy.back')}
      </Link>
      <h1>{t('buy.title')}</h1>
      <div className="s-plan">
        <p className="s-plan__price">{amount}</p>
        <p className="s-plan__per">
          {per ? `/${per} · ` : ''}
          {t('buy.perMonth')}
        </p>
        <ul>
          {[1, 2, 3, 4, 5].map((n) => (
            <li key={n}>
              <span aria-hidden="true">✓</span>
              {t(`buy.f${n}`)}
            </li>
          ))}
        </ul>
        {!ready || sp.soon ? (
          <p className="s-soon">{t('buy.soon')}</p>
        ) : !user ? (
          <>
            <p className="s-plan__login">{t('buy.loginFirst')}</p>
            <a href="/login?next=/kup" className="btn btn--primary s-cta">
              {t('buy.login')}
            </a>
          </>
        ) : (
          <form action={startCheckout}>
            <button className="btn btn--primary s-cta">{t('buy.go')}</button>
          </form>
        )}
      </div>
      <p className="s-legal-dark">
        {t('buy.legal')} <a href="/regulamin">{t('site.footer.terms')}</a>
      </p>
    </main>
  );
}
