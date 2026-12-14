import { Card, PageTitle } from '@/components/Card';
import { CopyButton } from '@/components/CopyButton';
import { buildPost, buildReel, categorize, CATEGORIES, type ContentJob, type CountryInfo } from '@/lib/content';
import { getCountries, getFx, localContent, plTitle } from '@/lib/jobs';
import { createClient } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';

const DEFAULT_TITLE = '{flag} {country} – {title} | {season} | {salary} | {accommodation} | {languages}';

export default async function ContentPage() {
  const supabase = await createClient();
  const [{ data: rows }, fx, countries, { data: tpl }] = await Promise.all([
    supabase
      .from('jobs')
      .select(
        'id, title, description, country, city, start_date, seasonality, accommodation, accommodation_cost, accommodation_currency, accommodation_cost_period, salary_min, salary_max, salary_currency, salary_period, salary_type, job_url, apply_url, pay_score, title_tr, content_tr, source:sources!jobs_primary_source_id_fkey(name)',
      )
      .eq('review_status', 'approved')
      .order('pay_score', { ascending: false, nullsFirst: false })
      .limit(200),
    getFx(supabase),
    getCountries(supabase),
    supabase.from('content_templates').select('body, brands!inner(slug)').eq('key', 'post_title').eq('brands.slug', 'pl').maybeSingle(),
  ]);
  const titleTpl = tpl?.body ?? DEFAULT_TITLE;

  const jobs: ContentJob[] = (rows ?? []).map((r) => {
    const lc = localContent(r);
    const items = (k: string) => lc?.sections.find((x) => x.k === k)?.items ?? [];
    return {
    ...r,
    title_pl: plTitle(r),
    summary_pl: lc?.summary ?? null,
    duties_pl: items('duties'),
    offer_pl: items('offer'),
    salary: {
      min: r.salary_min != null ? Number(r.salary_min) : null,
      max: r.salary_max != null ? Number(r.salary_max) : null,
      currency: r.salary_currency,
      period: r.salary_period,
      type: r.salary_type,
    },
    source_name: (r.source as { name?: string } | null)?.name ?? null,
    pay_score: r.pay_score != null ? Number(r.pay_score) : null,
    };
  });
  const ctry = (code: string): CountryInfo | undefined => countries[code];
  const posts = new Map(jobs.map((j) => [j.id, buildPost(j, ctry(j.country), fx.rates, fx.date, titleTpl)]));
  const reels = jobs
    .map((j) => buildReel(j, ctry(j.country), fx.rates))
    .filter((r): r is NonNullable<typeof r> => !!r)
    .slice(0, 5);

  const groups: { key: string; label: string; items: ContentJob[] }[] = [];
  const byCountry = new Map<string, ContentJob[]>();
  for (const j of jobs) byCountry.set(j.country, [...(byCountry.get(j.country) ?? []), j]);
  for (const [code, items] of byCountry) {
    const c = ctry(code);
    groups.push({ key: `c-${code}`, label: `${c?.flag ?? '🌍'} ${c?.name_pl ?? code}`, items });
  }
  for (const cat of CATEGORIES) {
    const items = jobs.filter((j) => categorize(j).includes(cat.key));
    if (items.length) groups.push({ key: cat.key, label: cat.label, items });
  }

  return (
    <>
      <PageTitle>{t('content.title')}</PageTitle>
      <p className="mb-4 text-sm text-muted">{t('content.help')}</p>
      {!jobs.length ? (
        <Card>
          <p className="text-muted">{t('content.empty')}</p>
        </Card>
      ) : (
        <>
          {!!reels.length && (
            <section className="mb-6">
              <h2 className="mb-2 font-semibold">🎬 {t('content.reels')}</h2>
              <ul className="flex flex-col gap-3">
                {reels.map((r) => (
                  <li key={r.jobId}>
                    <Card>
                      <p className="text-xs text-muted">{t('content.hook')}</p>
                      <p className="mb-2 text-lg leading-snug font-semibold whitespace-pre-line">{r.hook}</p>
                      <p className="text-xs text-muted">{t('content.caption')}</p>
                      <p className="mb-2 text-sm whitespace-pre-line">{r.caption}</p>
                      <p className="mb-2 text-sm text-accent">{r.hashtags.join(' ')}</p>
                      <p className="mb-3 text-xs text-muted">
                        {t('content.broll')}: {r.broll}
                      </p>
                      <div className="flex flex-wrap gap-2">
                        <CopyButton text={r.hook} label={`${t('content.copy')}: ${t('content.hook').toLowerCase()}`} done={t('content.copied')} />
                        <CopyButton
                          text={`${r.caption}\n\n${r.hashtags.join(' ')}`}
                          label={`${t('content.copy')}: ${t('content.caption').toLowerCase()}`}
                          done={t('content.copied')}
                        />
                      </div>
                    </Card>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <h2 className="mb-2 font-semibold">📝 {t('content.posts', { count: jobs.length })}</h2>
          {groups.map((g) => (
            <details key={g.key} className="mb-3 rounded-2xl border border-border bg-card p-4" open={groups[0].key === g.key}>
              <summary className="cursor-pointer font-medium">
                {g.label} <span className="text-muted">({g.items.length})</span>
              </summary>
              <div className="mt-3">
                <CopyButton
                  text={g.items.map((j) => posts.get(j.id)).join('\n\n———\n\n')}
                  label={t('content.copyAll')}
                  done={t('content.copied')}
                  className="mb-3 w-full"
                />
                <ul className="flex flex-col gap-3">
                  {g.items.map((j) => (
                    <li key={j.id} className="rounded-xl border border-border p-3">
                      <pre className="mb-2 font-sans text-sm whitespace-pre-wrap">{posts.get(j.id)}</pre>
                      <CopyButton text={posts.get(j.id) ?? ''} label={t('content.copy')} done={t('content.copied')} className="w-full" />
                    </li>
                  ))}
                </ul>
              </div>
            </details>
          ))}
        </>
      )}
    </>
  );
}
