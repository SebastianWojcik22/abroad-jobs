import Link from 'next/link';
import { AccommodationLine } from '@/components/AccommodationLine';
import { Card, PageTitle } from '@/components/Card';
import { ReviewButtons } from '@/components/ReviewButtons';
import { SalaryLine } from '@/components/SalaryLine';
import { createClient } from '@/lib/supabase/server';
import { DEFAULT_HOURS, getCountries, getFx, REVIEW_TABS, type ReviewStatus } from '@/lib/jobs';
import type { SalaryInput } from '@/lib/salary';
import { t } from '@/lib/i18n';

type Search = { status?: string; country?: string };

export default async function JobsPage({ searchParams }: { searchParams: Promise<Search> }) {
  const sp = await searchParams;
  const status: ReviewStatus = REVIEW_TABS.includes(sp.status as ReviewStatus) ? (sp.status as ReviewStatus) : 'pending';
  const country = sp.country && /^[A-Z]{2}$/.test(sp.country) ? sp.country : null;

  const supabase = await createClient();
  let q = supabase
    .from('jobs')
    .select(
      'id, title, employer_name, country, city, start_date, accommodation, accommodation_cost, accommodation_currency, accommodation_cost_period, salary_min, salary_max, salary_currency, salary_period, salary_type, review_status',
      { count: 'exact' },
    )
    .eq('review_status', status)
    .order('published_at', { ascending: false, nullsFirst: false })
    .limit(100);
  if (country) q = q.eq('country', country);

  const [{ data: jobs, count }, fx, countries] = await Promise.all([q, getFx(supabase), getCountries(supabase)]);
  const href = (p: Search) => {
    const s = new URLSearchParams();
    const st = p.status ?? status;
    if (st !== 'pending') s.set('status', st);
    const c = p.country === undefined ? country : p.country;
    if (c) s.set('country', c);
    const qs = s.toString();
    return `/oferty${qs ? `?${qs}` : ''}`;
  };

  return (
    <>
      <PageTitle>{t('jobs.title')}</PageTitle>

      <nav className="-mx-4 mb-3 flex gap-2 overflow-x-auto px-4 pb-1">
        {REVIEW_TABS.map((s) => (
          <Link
            key={s}
            href={href({ status: s })}
            className={`shrink-0 rounded-full px-4 py-2 text-sm ${
              s === status ? 'bg-accent font-semibold text-white dark:text-black' : 'border border-border bg-card'
            }`}
          >
            {t(`jobs.tab.${s}`)}
          </Link>
        ))}
      </nav>

      <nav className="-mx-4 mb-4 flex gap-2 overflow-x-auto px-4 pb-1">
        <Link
          href={href({ country: '' })}
          className={`shrink-0 rounded-full px-3 py-1.5 text-sm ${!country ? 'bg-fg text-bg' : 'border border-border'}`}
        >
          {t('jobs.filter.allCountries')}
        </Link>
        {Object.values(countries).map((c) => (
          <Link
            key={c.country}
            href={href({ country: c.country })}
            className={`shrink-0 rounded-full px-3 py-1.5 text-sm ${
              country === c.country ? 'bg-fg text-bg' : 'border border-border'
            }`}
          >
            {c.flag} {c.name_pl}
          </Link>
        ))}
      </nav>

      <p className="mb-2 text-sm text-muted">{t('jobs.count', { count: count ?? 0 })}</p>

      {!jobs?.length ? (
        <Card>
          <p className="text-muted">{t('jobs.empty')}</p>
        </Card>
      ) : (
        <ul className="flex flex-col gap-3">
          {jobs.map((j) => {
            const c = countries[j.country];
            const salary: SalaryInput = {
              min: j.salary_min != null ? Number(j.salary_min) : null,
              max: j.salary_max != null ? Number(j.salary_max) : null,
              currency: j.salary_currency,
              period: j.salary_period,
              type: j.salary_type,
            };
            return (
              <li key={j.id}>
                <Card>
                  <Link href={`/oferty/${j.id}`} className="block">
                    <p className="text-sm text-muted">
                      {c?.flag ?? '🌍'} {c?.name_pl ?? j.country}
                      {j.city ? ` · ${j.city}` : ''}
                    </p>
                    <p className="mt-0.5 text-lg leading-snug font-semibold">{j.title}</p>
                    <div className="mt-2">
                      <SalaryLine salary={salary} rates={fx.rates} hours={c?.hours_per_week ?? DEFAULT_HOURS} />
                    </div>
                    <AccommodationLine job={j} className="mt-1 text-sm text-muted" />
                  </Link>
                  <div className="mt-3">
                    <ReviewButtons id={j.id} status={j.review_status} />
                  </div>
                </Card>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
