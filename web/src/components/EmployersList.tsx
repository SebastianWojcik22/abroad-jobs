import Link from 'next/link';
import { Card, PageTitle } from '@/components/Card';
import { getCountries } from '@/lib/jobs';
import { createClient } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';

import { CrmTabs } from '@/components/CrmTabs';

export type EmployerSearch = { country?: string; q?: string; contact?: string; page?: string };
type Search = EmployerSearch;
export type EmployerKind = 'jobs' | 'directory';

const PAGE = 100;

/** jobs = firmy z pobranych ofert; directory = katalog firm do kontaktu (OpenStreetMap: hotele, restauracje...). */
export async function EmployersList({ sp, kind }: { sp: Search; kind: EmployerKind }) {
  const base = kind === 'jobs' ? '/crm/pracodawcy' : '/crm/firmy';
  const country = sp.country && /^[A-Z]{2}$/.test(sp.country) ? sp.country : null;
  const q = (sp.q ?? '').trim().slice(0, 60).replace(/[%_,()]/g, '');
  const contact = sp.contact === 'email' || sp.contact === 'any' || sp.contact === 'careers' ? sp.contact : null;
  const page = Math.max(0, Math.min(500, Number.parseInt(sp.page ?? '0', 10) || 0));
  const supabase = await createClient();
  const { data: osm } = await supabase.from('sources').select('id').eq('slug', 'osm_employers').maybeSingle();
  let query = supabase
    .from('employers')
    .select('id, name, country, city, website_url, org_number, industry, contact_email, contact_phone, careers_url, careers_roles, notes, jobs(count)', { count: 'exact' })
    .eq('jobs.review_status', 'pending')
    .order('last_seen_at', { ascending: false })
    .order('name')
    .range(page * PAGE, page * PAGE + PAGE - 1);
  if (osm?.id) query = kind === 'directory' ? query.eq('source_id', osm.id) : query.or(`source_id.is.null,source_id.neq.${osm.id}`);
  if (country) query = query.eq('country', country);
  if (q) query = query.or(`name.ilike.%${q}%,city.ilike.%${q}%,industry.ilike.%${q}%`);
  if (contact === 'email') query = query.not('contact_email', 'is', null);
  if (contact === 'careers') query = query.not('careers_url', 'is', null);
  if (contact === 'any') query = query.or('contact_email.not.is.null,contact_phone.not.is.null');
  const [{ data: employers, count }, countries] = await Promise.all([query, getCountries(supabase)]);
  const href = (p: Search) => {
    const u = new URLSearchParams();
    const c = p.country === undefined ? country : p.country;
    if (c) u.set('country', c);
    if (q) u.set('q', q);
    const ct = p.contact === undefined ? contact : p.contact;
    if (ct) u.set('contact', ct);
    if (p.page && p.page !== '0') u.set('page', p.page);
    const qs = u.toString();
    return `${base}${qs ? `?${qs}` : ''}`;
  };
  const pages = Math.ceil((count ?? 0) / PAGE);

  return (
    <>
      <PageTitle>{t(`employers.title.${kind}`)}</PageTitle>
      <CrmTabs active={kind === 'jobs' ? 'employers' : 'directory'} />
      <p className="mb-3 text-xs text-muted">{t(`employers.help.${kind}`)}</p>
      <form className="mb-3">
        {country && <input type="hidden" name="country" value={country} />}
        {contact && <input type="hidden" name="contact" value={contact} />}
        <input
          name="q"
          defaultValue={q}
          placeholder={t('employers.search')}
          className="h-12 w-full rounded-xl border border-border bg-card px-3 text-base outline-none focus:border-accent"
        />
      </form>
      <nav className="-mx-4 mb-3 flex gap-2 overflow-x-auto px-4 pb-1">
        <Link href={href({ country: '' })} className={`shrink-0 rounded-full px-3 py-1.5 text-sm ${!country ? 'bg-fg text-bg' : 'border border-border'}`}>
          {t('jobs.filter.allCountries')}
        </Link>
        {Object.values(countries).map((c) => (
          <Link
            key={c.country}
            href={href({ country: c.country })}
            className={`shrink-0 rounded-full px-3 py-1.5 text-sm ${country === c.country ? 'bg-fg text-bg' : 'border border-border'}`}
          >
            {c.flag} {c.name_pl}
          </Link>
        ))}
      </nav>
      <nav className="-mx-4 mb-3 flex gap-2 overflow-x-auto px-4 pb-1 text-sm">
        {(['', 'any', 'email', 'careers'] as const).map((ct) => (
          <Link
            key={ct || 'all'}
            href={href({ contact: ct })}
            className={`rounded-full px-3 py-1.5 ${(contact ?? '') === ct ? 'bg-fg text-bg' : 'border border-border'}`}
          >
            {t(`employers.contact.${ct || 'all'}`)}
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
                      {e.notes && <p className="mt-1 text-xs whitespace-pre-line text-muted">{e.notes}</p>}
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-1">
                      {kind === 'jobs' && (
                      <Link
                        href={`/oferty?q=${encodeURIComponent(e.name)}`}
                        className="rounded-full bg-accent/15 px-2 py-0.5 text-xs text-accent"
                      >
                        {t('employers.jobs', { count: n })}
                      </Link>
                      )}
                      {e.website_url && (
                        <a href={e.website_url} target="_blank" rel="noopener noreferrer" className="text-sm text-accent">
                          {t('employers.website')}
                        </a>
                      )}
                      {e.careers_url && (
                        <a href={e.careers_url} target="_blank" rel="noopener noreferrer" className="text-sm font-semibold text-accent">
                          {t('crm.offers')}
                        </a>
                      )}
                      {!!e.careers_roles && (
                        <span className="text-xs text-muted">{t('employers.roles', { count: e.careers_roles })}</span>
                      )}
                    </div>
                  </div>
                </Card>
              </li>
            );
          })}
        </ul>
      )}
      {pages > 1 && (
        <nav className="mt-4 flex items-center justify-between text-sm">
          {page > 0 ? (
            <Link href={href({ page: String(page - 1) })} className="flex h-11 items-center rounded-xl border border-border px-4">
              {t('employers.prev')}
            </Link>
          ) : (
            <span />
          )}
          <span className="text-muted">{t('employers.page', { page: page + 1, pages })}</span>
          {page + 1 < pages ? (
            <Link href={href({ page: String(page + 1) })} className="flex h-11 items-center rounded-xl border border-border px-4">
              {t('employers.next')}
            </Link>
          ) : (
            <span />
          )}
        </nav>
      )}
      {kind === 'directory' && <p className="mt-4 text-xs text-muted">{t('employers.osm')}</p>}
    </>
  );
}
