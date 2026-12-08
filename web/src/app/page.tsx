import type { Metadata } from 'next';
import Link from 'next/link';
import { TeaserCard, type Teaser } from '@/components/site/TeaserCard';
import { PRICE_LABEL } from '@/lib/billing';
import { DEFAULT_HOURS, getCountries, getFx } from '@/lib/jobs';
import { createClient } from '@/lib/supabase/server';
import { plural, t } from '@/lib/i18n';
import { LEVELS, parseLevel } from '@/lib/filters';

export const revalidate = 600; // strona sprzedażowa odświeżana co 10 min (filtr ?level renderuje dynamicznie)

export const metadata: Metadata = {
  title: t('site.title'),
  description: t('site.sub'),
  robots: { index: true, follow: true },
  openGraph: { title: t('site.title'), description: t('site.sub'), type: 'website' },
};

const SHOWN = 30;
const ctaCls =
  'flex h-14 w-full items-center justify-center rounded-2xl bg-accent px-6 text-center text-lg font-bold text-white shadow-[0_6px_20px_-6px] shadow-accent/60 transition-transform active:scale-[0.98] dark:text-black';

function Stat({ n, forms }: { n: number; forms: string }) {
  return (
    <div className="rounded-2xl border border-border bg-card px-3 py-3 text-center">
      <p className="text-2xl font-extrabold tracking-tight tabular-nums">{n.toLocaleString('pl-PL')}</p>
      <p className="text-xs text-muted">{plural(n, forms)}</p>
    </div>
  );
}

export default async function Home({ searchParams }: { searchParams: Promise<{ level?: string }> }) {
  const level = parseLevel((await searchParams).level);
  const supabase = await createClient();
  const [{ data: teaserData }, { data: stats }, fx, countries] = await Promise.all([
    supabase.rpc('public_teasers', { max_rows: 200 }),
    supabase.rpc('public_stats'),
    getFx(supabase),
    getCountries(supabase),
  ]);
  const teasers = (teaserData as Teaser[] | null) ?? [];
  const s = (stats as { approved: number; countries: number; with_salary: number }[] | null)?.[0];
  const cta = t('site.cta', { price: PRICE_LABEL });
  const filtered = teasers.filter((j) => !level || j.experience_level === level);
  const shown = filtered.slice(0, SHOWN);
  const hidden = Math.max(0, (level ? filtered.length : (s?.approved ?? filtered.length)) - shown.length);
  const countByLevel = (lv: string | null) => (lv ? teasers.filter((j) => j.experience_level === lv).length : teasers.length);
  const inBase = [...new Set(teasers.map((j) => j.country))].filter((c) => countries[c]);

  return (
    <main className="mx-auto max-w-2xl px-4 pt-[max(1.25rem,env(safe-area-inset-top))] pb-32">
      <header>
        <p className="inline-flex rounded-full bg-accent-soft px-3 py-1.5 text-xs font-semibold text-accent">
          {t('site.badge')}
        </p>
        <h1 className="mt-4 text-[2rem] leading-[1.1] font-extrabold tracking-tight">{t('site.hero')}</h1>
        <p className="mt-3 text-base leading-relaxed text-muted">{t('site.sub')}</p>
        {s && s.approved > 0 && (
          <div className="mt-5 grid grid-cols-3 gap-2">
            <Stat n={s.approved} forms={t('site.stat.offers')} />
            <Stat n={s.countries} forms={t('site.stat.countries')} />
            <Stat n={s.with_salary} forms={t('site.stat.salary')} />
          </div>
        )}
        <Link href="/kup" className={`${ctaCls} mt-5`}>
          {cta}
        </Link>
        <p className="mt-2 text-center text-xs text-muted">{t('site.ctaNote')}</p>
        <Link
          href="/login"
          className="mt-3 flex h-11 items-center justify-center text-sm font-medium text-fg underline underline-offset-4"
        >
          {t('site.login')}
        </Link>
      </header>

      {inBase.length > 0 && (
        <section className="mt-8">
          <h2 className="text-sm font-semibold text-muted">{t('site.countriesTitle')}</h2>
          <ul className="mt-2 flex flex-wrap gap-1.5">
            {inBase.map((c) => (
              <li key={c} className="rounded-full border border-border bg-card px-3 py-1.5 text-sm">
                <span aria-hidden>{countries[c].flag}</span> {countries[c].name_pl}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="mt-8" id="oferty">
        <h2 className="text-xl font-bold tracking-tight">{t('site.offersTitle')}</h2>
        <p className="mt-1 text-sm text-muted">{t('site.offersSub')}</p>
        <nav className="-mx-4 mt-3 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none]">
          {[null, ...LEVELS].filter((lv) => !lv || teasers.length >= 200 || countByLevel(lv) > 0 || level === lv).map((lv) => {
            const active = level === lv;
            return (
              <Link
                key={lv ?? 'all'}
                href={lv ? `/?level=${lv}#oferty` : '/#oferty'}
                scroll={false}
                aria-current={active ? 'page' : undefined}
                className={`flex h-10 shrink-0 items-center gap-1.5 rounded-full px-4 text-sm font-medium ${active ? 'bg-fg text-bg' : 'border border-border bg-card'}`}
              >
                {t(`level.${lv ?? 'all'}`)}
                {teasers.length < 200 && (
                  <span className={`tabular-nums ${active ? 'opacity-70' : 'text-muted'}`}>{countByLevel(lv)}</span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="mt-3 flex flex-col gap-3">
          {!shown.length ? (
            <p className="rounded-3xl border border-border bg-card p-5 text-muted">{t('site.noOffers')}</p>
          ) : (
            shown.map((j, i) => (
              <div key={j.id}>
                <TeaserCard
                  job={j}
                  country={countries[j.country]}
                  rates={fx.rates}
                  hours={countries[j.country]?.hours_per_week ?? DEFAULT_HOURS}
                />
                {i % 8 === 7 && i < shown.length - 1 && (
                  <Link href="/kup" className={`${ctaCls} mt-3`}>
                    {cta}
                  </Link>
                )}
              </div>
            ))
          )}
          {hidden > 0 && (
            <Link
              href="/kup"
              className="flex min-h-14 items-center justify-center rounded-3xl border-2 border-dashed border-accent/40 bg-accent-soft px-4 py-4 text-center font-semibold text-accent"
            >
              {t('site.more', { n: hidden.toLocaleString('pl-PL') })}
            </Link>
          )}
        </div>
      </section>

      <section className="mt-10">
        <h2 className="text-xl font-bold tracking-tight">{t('site.how.title')}</h2>
        <ol className="mt-3 space-y-2">
          {[1, 2, 3].map((n) => (
            <li key={n} className="flex gap-3 rounded-2xl border border-border bg-card p-4">
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-accent text-sm font-bold text-white dark:text-black">
                {n}
              </span>
              <p className="text-sm leading-relaxed">{t(`site.how.${n}`)}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="mt-10">
        <h2 className="text-xl font-bold tracking-tight">{t('site.faq.title')}</h2>
        <div className="mt-3 divide-y divide-border overflow-hidden rounded-2xl border border-border bg-card">
          {[1, 2, 3, 4].map((n) => (
            <details key={n} className="group">
              <summary className="flex min-h-14 cursor-pointer items-center justify-between gap-3 px-4 py-3 font-medium">
                {t(`site.faq.q${n}`)}
                <span aria-hidden className="text-muted transition-transform group-open:rotate-45">
                  +
                </span>
              </summary>
              <p className="px-4 pb-4 text-sm leading-relaxed text-muted">{t(`site.faq.a${n}`)}</p>
            </details>
          ))}
        </div>
      </section>

      <footer className="mt-10 space-y-2 text-center text-xs text-muted">
        <p>{t('site.footer.note')}</p>
        <Link href="/regulamin" className="inline-flex h-10 items-center underline underline-offset-4">
          {t('site.footer.terms')}
        </Link>
      </footer>

      <div className="fixed inset-x-0 bottom-0 z-10 border-t border-border bg-bg/90 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur-md">
        <div className="mx-auto max-w-2xl">
          <Link href="/kup" className={ctaCls}>
            {cta}
          </Link>
        </div>
      </div>
    </main>
  );
}
