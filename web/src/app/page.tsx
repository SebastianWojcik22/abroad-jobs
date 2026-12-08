import type { Metadata } from 'next';
import Link from 'next/link';
import { TeaserCard, type Teaser } from '@/components/site/TeaserCard';
import { PRICE_LABEL } from '@/lib/billing';
import { DEFAULT_HOURS, getCountries, getFx } from '@/lib/jobs';
import { createClient } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';

export const revalidate = 600; // strona sprzedażowa odświeżana co 10 min

export const metadata: Metadata = {
  title: t('site.title'),
  description: t('site.sub'),
  robots: { index: true, follow: true },
  openGraph: { title: t('site.title'), description: t('site.sub'), type: 'website' },
};

const ctaCls =
  'flex h-14 w-full items-center justify-center text-center rounded-2xl bg-accent px-6 text-lg font-bold text-white shadow-md active:scale-[0.98] dark:text-black';

export default async function Home() {
  const supabase = await createClient();
  const [{ data: teasers }, { data: stats }, fx, countries] = await Promise.all([
    supabase.rpc('public_teasers', { max_rows: 40 }),
    supabase.rpc('public_stats'),
    getFx(supabase),
    getCountries(supabase),
  ]);
  const s = (stats as { approved: number; countries: number; with_salary: number }[] | null)?.[0];
  const cta = t('site.cta', { price: PRICE_LABEL });

  return (
    <main className="mx-auto max-w-2xl px-4 pt-[max(1.5rem,env(safe-area-inset-top))] pb-28">
      <header className="mb-6">
        <h1 className="text-3xl leading-tight font-extrabold">{t('site.hero')}</h1>
        <p className="mt-3 text-base text-muted">{t('site.sub')}</p>
        {s && s.approved > 0 && (
          <p className="mt-3 text-sm font-medium">
            {t('site.stats', { approved: s.approved, countries: s.countries, salary: s.with_salary })}
          </p>
        )}
        <Link href="/kup" className={`${ctaCls} mt-5`}>
          {cta}
        </Link>
        <Link href="/login" className="mt-3 block text-center text-sm text-muted underline">
          {t('site.login')}
        </Link>
      </header>

      <section className="flex flex-col gap-3">
        {!(teasers as Teaser[] | null)?.length ? (
          <p className="rounded-2xl border border-border bg-card p-4 text-muted">{t('site.noOffers')}</p>
        ) : (
          (teasers as Teaser[]).map((j, i) => (
            <div key={j.id}>
              <TeaserCard
                job={j}
                country={countries[j.country]}
                rates={fx.rates}
                hours={countries[j.country]?.hours_per_week ?? DEFAULT_HOURS}
              />
              {i % 6 === 5 && (
                <Link href="/kup" className={`${ctaCls} mt-3`}>
                  {cta}
                </Link>
              )}
            </div>
          ))
        )}
      </section>

      <section className="mt-8 rounded-2xl border border-border bg-card p-5">
        <h2 className="mb-2 text-lg font-bold">{t('site.how.title')}</h2>
        <ol className="list-decimal space-y-1.5 pl-5 text-sm">
          <li>{t('site.how.1')}</li>
          <li>{t('site.how.2')}</li>
          <li>{t('site.how.3')}</li>
        </ol>
      </section>
      <section className="mt-4 rounded-2xl border border-border bg-card p-5">
        <h2 className="mb-2 text-lg font-bold">{t('site.trust.title')}</h2>
        <ul className="list-disc space-y-1.5 pl-5 text-sm">
          <li>{t('site.trust.1')}</li>
          <li>{t('site.trust.2')}</li>
          <li>{t('site.trust.3')}</li>
        </ul>
      </section>
      <footer className="mt-6 text-center text-xs text-muted">
        <Link href="/regulamin" className="underline">
          Regulamin
        </Link>
      </footer>

      <div className="fixed inset-x-0 bottom-0 z-10 border-t border-border bg-bg/95 p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur">
        <div className="mx-auto max-w-2xl">
          <Link href="/kup" className={ctaCls}>
            {cta}
          </Link>
        </div>
      </div>
    </main>
  );
}
