import Link from 'next/link';
import { Card, PageTitle } from '@/components/Card';
import { getCountries } from '@/lib/jobs';
import { createClient } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';

type Search = { country?: string; q?: string };

export default async function EmployersPage({ searchParams }: { searchParams: Promise<Search> }) {
  const sp = await searchParams;
  const country = sp.country && /^[A-Z]{2}$/.test(sp.country) ? sp.country : null;
  const q = (sp.q ?? '').trim().slice(0, 60);
  const supabase = await createClient();
  let query = supabase
    .from('employers')
    .select('id, name, country, city, website_url, org_number, industry, contact_email, contact_phone, jobs(count)', { count: 'exact' })
    .eq('jobs.review_status', 'pending')
    .order('last_seen_at', { ascending: false })
    .limit(150);
  if (country) query = query.eq('country', country);
  if (q) query = query.ilike('name', `%${q.replace(/[%_]/g, '')}%`);
  const [{ data: employers, count }, countries] = await Promise.all([query, getCountries(supabase)]);

  return (
    <>
      <PageTitle>{t('employers.title')}</PageTitle>
      <nav className="mb-3 grid grid-cols-2 gap-2 text-sm">
        <Link href="/crm" className="flex h-11 items-center justify-center rounded-xl border border-border bg-card">
          {t('crm.tab.agencies')}
        </Link>
        <span className="flex h-11 items-center justify-center rounded-xl bg-accent font-semibold text-white dark:text-black">
          {t('crm.tab.employers')}
        </span>
      </nav>
      <p className="mb-3 text-xs text-muted">{t('employers.help')}</p>
      <form className="mb-3">
        {country && <input type="hidden" name="country" value={country} />}
        <input
          name="q"
          defaultValue={q}
          placeholder={t('employers.search')}
          className="h-12 w-full rounded-xl border border-border bg-card px-3 text-base outline-none focus:border-accent"
        />
      </form>
      <nav className="-mx-4 mb-3 flex gap-2 overflow-x-auto px-4 pb-1">
        <Link href="/crm/pracodawcy" className={`shrink-0 rounded-full px-3 py-1.5 text-sm ${!country ? 'bg-fg text-bg' : 'border border-border'}`}>
          {t('jobs.filter.allCountries')}
        </Link>
        {Object.values(countries).map((c) => (
          <Link
            key={c.country}
            href={`/crm/pracodawcy?country=${c.country}`}
            className={`shrink-0 rounded-full px-3 py-1.5 text-sm ${country === c.country ? 'bg-fg text-bg' : 'border border-border'}`}
          >
            {c.flag} {c.name_pl}
          </Link>
        ))}
      </nav>
      <p className="mb-2 text-sm text-muted">{t('employers.count', { count: count ?? 0 })}</p>
      {!employers?.length ? (
        <Card>
          <p className="text-muted">{t('employers.empty')}</p>
        </Card>
      ) : (
        <ul className="flex flex-col gap-2">
          {employers.map((e) => {
            const c = countries[e.country];
            const n = (e.jobs as { count: number }[] | null)?.[0]?.count ?? 0;
            return (
              <li key={e.id}>
                <Card>
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="truncate font-semibold">{e.name}</p>
                      <p className="truncate text-sm text-muted">
                        {c?.flag ?? '🌍'} {[e.city, e.industry].filter(Boolean).join(' · ') || c?.name_pl}
                      </p>
                      {e.org_number && <p className="text-xs text-muted">{t('employers.orgnr', { nr: e.org_number })}</p>}
                      {e.contact_email && (
                        <a href={`mailto:${e.contact_email}`} className="block truncate text-sm text-accent">
                          {t('employers.email', { email: e.contact_email })}
                        </a>
                      )}
                      {e.contact_phone && (
                        <a href={`tel:${e.contact_phone}`} className="block text-sm text-accent">
                          {t('employers.phone', { phone: e.contact_phone })}
                        </a>
                      )}
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-1">
                      <Link
                        href={`/oferty?q=${encodeURIComponent(e.name)}`}
                        className="rounded-full bg-accent/15 px-2 py-0.5 text-xs text-accent"
                      >
                        {t('employers.jobs', { count: n })}
                      </Link>
                      {e.website_url && (
                        <a href={e.website_url} target="_blank" rel="noopener noreferrer" className="text-sm text-accent">
                          {t('employers.website')}
                        </a>
                      )}
                    </div>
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
