import Link from 'next/link';
import { AccommodationLine } from '@/components/AccommodationLine';
import { Card, PageTitle } from '@/components/Card';
import { CheckResult, CheckSummary } from '@/components/CheckResult';
import { ReviewCard } from '@/components/ReviewButtons';
import { Requirements } from '@/components/Requirements';
import { SalaryLine } from '@/components/SalaryLine';
import { getSessionWithRole } from '@/lib/supabase/server';
import {
  DEFAULT_HOURS,
  findByRef,
  getCountries,
  getFx,
  getMinWages,
  getRefs,
  minWageFor,
  plTitle,
  REVIEW_TABS,
  type ReviewStatus,
} from '@/lib/jobs';
import type { SalaryInput } from '@/lib/salary';
import { t } from '@/lib/i18n';
import { stripEmoji } from '@/lib/description';
import {
  BASIC_LEVELS,
  CATS,
  IT_SUBS,
  parseLevel,
  parseList,
  PRO_CATS,
  refFromTerm,
  SEGMENTS,
  subKey,
  toggle,
  type Segment,
} from '@/lib/filters';

type Search = {
  status?: string;
  country?: string;
  sort?: string;
  q?: string;
  salary?: string;
  level?: string;
  cat?: string;
  seg?: string;
  sub?: string;
};

export default async function JobsPage({ searchParams }: { searchParams: Promise<Search> }) {
  const sp = await searchParams;
  const status: ReviewStatus = REVIEW_TABS.includes(sp.status as ReviewStatus)
    ? (sp.status as ReviewStatus)
    : 'pending';
  const country = sp.country && /^[A-Z]{2}$/.test(sp.country) ? sp.country : null;
  const sort = sp.sort === 'newest' ? 'newest' : 'pay'; // domyślnie najlepiej płatne
  const onlySalary = sp.salary !== 'all'; // domyślnie tylko oferty z podaną stawką
  const level = parseLevel(sp.level);
  const seg: Segment = sp.seg === 'pro' ? 'pro' : 'basic';
  const catList: readonly string[] = seg === 'pro' ? PRO_CATS : CATS;
  const cats = parseList(catList, sp.cat);
  const subs = seg === 'pro' && cats.includes('it') ? parseList(IT_SUBS, sp.sub) : [];

  const term = (sp.q ?? '')
    .trim()
    .replace(/[%_,()]/g, '')
    .slice(0, 60);
  const { supabase, role } = await getSessionWithRole();
  const canEdit = role === 'owner' || role === 'editor';
  let q = supabase
    .from('jobs')
    .select(
      'id, title, employer_name, country, city, region, occupation, start_date, accommodation, accommodation_cost, accommodation_currency, accommodation_cost_period, salary_min, salary_max, salary_currency, salary_period, salary_type, review_status, pay_score, quality_score, experience_level, category, subcategory, segment, requirements, check_result, review_manual, title_tr',
      { count: 'exact' },
    )
    .order(sort === 'pay' ? 'monthly_pln' : 'published_at', {
      ascending: false,
      nullsFirst: false,
    })
    .order('published_at', { ascending: false, nullsFirst: false })
    .limit(100);
  // numer oferty (#12345) znajduje ją w każdej zakładce i segmencie
  const ref = refFromTerm(term);
  const refId = ref ? await findByRef(supabase, ref) : null;
  if (refId) {
    q = q.eq('id', refId);
  } else {
    q = q.eq('review_status', status);
    if (onlySalary) q = q.not('salary_min', 'is', null);
    q = q.eq('segment', seg);
    if (level && seg === 'basic') q = q.eq('experience_level', level);
    if (cats.length) q = q.in('category', cats);
    if (subs.length) q = q.in('subcategory', subs);
    if (country) q = q.eq('country', country);
    if (term) q = q.or(`employer_name.ilike.%${term}%,title.ilike.%${term}%`);
  }

  const [{ data: jobs, count }, fx, countries, minWages] = await Promise.all([
    q,
    getFx(supabase),
    getCountries(supabase),
    getMinWages(supabase),
  ]);
  const refs = await getRefs(
    supabase,
    (jobs ?? []).map((j) => j.id),
  );
  const href = (p: Search) => {
    const s = new URLSearchParams();
    const st = p.status ?? status;
    if (st !== 'pending') s.set('status', st);
    const c = p.country === undefined ? country : p.country;
    if (c) s.set('country', c);
    const so = p.sort ?? sort;
    if (so !== 'pay') s.set('sort', so);
    const sa = p.salary ?? (onlySalary ? 'only' : 'all');
    if (sa === 'all') s.set('salary', 'all');
    if (term) s.set('q', term);
    const sg = p.seg ?? seg;
    if (sg !== 'basic') s.set('seg', sg);
    const changedSeg = sg !== seg; // zmiana rodzaju pracy czyści branże, poziom i specjalizacje
    const ct = changedSeg ? '' : (p.cat ?? cats.join(','));
    if (ct) s.set('cat', ct);
    const sb = changedSeg ? '' : (p.sub ?? subs.join(','));
    if (sb && ct.split(',').includes('it')) s.set('sub', sb);
    const lv = p.level === undefined ? level : p.level;
    if (lv && sg === 'basic' && !changedSeg) s.set('level', lv);
    const qs = s.toString();
    return `/oferty${qs ? `?${qs}` : ''}`;
  };

  return (
    <>
      <PageTitle>{t('jobs.title')}</PageTitle>
      {canEdit && (
        <Link
          href="/oferty/nowa"
          className="mb-4 flex h-12 items-center justify-center rounded-xl border border-dashed border-border text-sm font-medium"
        >
          {t('jobs.manual.add')}
        </Link>
      )}

      <CheckSummary supabase={supabase} />

      <form action="/oferty" className="mb-3">
        <input
          type="search"
          name="q"
          defaultValue={term}
          placeholder={t('jobs.search')}
          className="h-12 w-full rounded-xl border border-border bg-card px-4"
        />
      </form>

      <nav className="mb-3 grid grid-cols-3 gap-1.5">
        {REVIEW_TABS.map((s) => (
          <Link
            key={s}
            href={href({ status: s })}
            className={`rounded-full px-2 py-2 text-center text-sm ${
              s === status ? 'bg-accent font-semibold text-white dark:text-black' : 'border border-border bg-card'
            }`}
          >
            {t(`jobs.tab.${s}`)}
          </Link>
        ))}
      </nav>

      <nav className="mb-3 grid grid-cols-2 gap-2">
        {SEGMENTS.map((sg) => (
          <Link
            key={sg}
            href={href({ seg: sg })}
            className={`flex h-14 items-center justify-center rounded-xl text-base ${
              seg === sg ? 'bg-accent font-semibold text-white dark:text-black' : 'border border-border bg-card'
            }`}
          >
            {t(`jobs.seg.${sg}`)}
          </Link>
        ))}
      </nav>

      <Card>
        <p className="mb-2 text-sm font-semibold">{t(seg === 'pro' ? 'jobs.f.proCats' : 'jobs.f.cats')}</p>
        <div className="grid grid-cols-2 gap-2">
          {catList.map((c) => {
            const on = cats.includes(c);
            return (
              <Link
                key={c}
                href={href({
                  cat: toggle(cats, c).join(','),
                  sub: c === 'it' && on ? '' : undefined,
                })}
                className={`flex min-h-11 items-center gap-2 rounded-xl px-3 text-sm ${
                  on ? 'bg-accent/15 font-semibold' : 'border border-border'
                }`}
              >
                <span
                  aria-hidden
                  className={`grid size-5 shrink-0 place-items-center rounded-md border text-xs font-bold ${
                    on ? 'border-accent bg-accent text-white dark:text-black' : 'border-border bg-card'
                  }`}
                >
                  {on ? '✓' : ''}
                </span>
                {stripEmoji(t(`cat.${c}`))}
              </Link>
            );
          })}
        </div>
        {seg === 'pro' && cats.includes('it') && (
          <>
            <p className="mt-4 mb-2 text-sm font-semibold">{t('jobs.f.itSubs')}</p>
            <div className="grid grid-cols-2 gap-2">
              {IT_SUBS.map((sb) => {
                const on = subs.includes(sb);
                return (
                  <Link
                    key={sb}
                    href={href({ sub: toggle(subs, sb).join(',') })}
                    className={`flex min-h-11 items-center gap-2 rounded-xl px-3 text-sm ${
                      on ? 'bg-accent/15 font-semibold' : 'border border-border'
                    }`}
                  >
                    <span
                      aria-hidden
                      className={`grid size-5 shrink-0 place-items-center rounded-md border text-xs font-bold ${
                        on ? 'border-accent bg-accent text-white dark:text-black' : 'border-border bg-card'
                      }`}
                    >
                      {on ? '✓' : ''}
                    </span>
                    {stripEmoji(t(`sub.${sb}`))}
                  </Link>
                );
              })}
            </div>
          </>
        )}
        {cats.length > 0 && (
          <Link href={href({ cat: '', sub: '' })} className="mt-3 block text-center text-sm text-muted underline">
            {t('jobs.f.clear')}
          </Link>
        )}
      </Card>

      <details className="my-3 rounded-xl border border-border bg-card">
        <summary className="flex min-h-11 cursor-pointer items-center px-4 text-sm">
          {t('jobs.f.country')}:{' '}
          <strong className="ml-1">
            {country
              ? `${countries[country]?.flag ?? ''} ${countries[country]?.name_pl ?? country}`
              : t('jobs.filter.allCountries')}
          </strong>
          <span className="ml-auto" aria-hidden>
            ▾
          </span>
        </summary>
        <div className="grid grid-cols-2 gap-2 p-3 pt-0">
          <Link
            href={href({ country: '' })}
            className={`flex min-h-11 items-center rounded-xl px-3 text-sm ${!country ? 'bg-fg text-bg' : 'border border-border'}`}
          >
            {t('jobs.filter.allCountries')}
          </Link>
          {Object.values(countries).map((c) => (
            <Link
              key={c.country}
              href={href({ country: c.country })}
              className={`flex min-h-11 items-center rounded-xl px-3 text-sm ${
                country === c.country ? 'bg-fg text-bg' : 'border border-border'
              }`}
            >
              {c.flag} {c.name_pl}
            </Link>
          ))}
        </div>
      </details>

      <nav className="mb-3 grid grid-cols-2 gap-2 text-sm">
        {(['only', 'all'] as const).map((sa) => (
          <Link
            key={sa}
            href={href({ salary: sa })}
            className={`flex h-10 items-center justify-center rounded-xl ${
              (sa === 'only') === onlySalary
                ? 'bg-accent font-semibold text-white dark:text-black'
                : 'border border-border bg-card'
            }`}
          >
            {t(`jobs.salaryFilter.${sa}`)}
          </Link>
        ))}
      </nav>

      {seg === 'basic' && (
        <nav className="mb-3 grid grid-cols-2 gap-2 text-sm">
          {[null, ...BASIC_LEVELS].map((lv) => (
            <Link
              key={lv ?? 'all'}
              href={href({ level: lv ?? '' })}
              className={`flex min-h-11 items-center justify-center rounded-xl px-2 text-center ${
                level === lv ? 'bg-fg text-bg' : 'border border-border'
              }`}
            >
              {stripEmoji(t(`level.${lv ?? 'all'}`))}
            </Link>
          ))}
        </nav>
      )}

      <div className="mb-2 flex items-center justify-between text-sm">
        <span className="text-muted">{t('jobs.count', { count: count ?? 0 })}</span>
        <span className="flex gap-1">
          {(['pay', 'newest'] as const).map((so) => (
            <Link
              key={so}
              href={href({ sort: so })}
              className={`rounded-full px-3 py-1 ${so === sort ? 'bg-fg text-bg' : 'border border-border'}`}
            >
              {t(`jobs.sort.${so}`)}
            </Link>
          ))}
        </span>
      </div>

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
                <ReviewCard id={j.id} status={j.review_status} canEdit={canEdit} approveBlocked={j.salary_min == null}>
                  <Link href={`/oferty/${j.id}`} className="block">
                    <p className="text-sm text-muted">
                      {c?.flag ?? '🌍'} {c?.name_pl ?? j.country}
                      {j.city ? ` · ${j.city}` : ''}
                      {refs.get(j.id) ? ` · #${refs.get(j.id)}` : ''}
                    </p>
                    <p className="mt-0.5 text-lg leading-snug font-semibold">{plTitle(j)}</p>
                    {plTitle(j) !== j.title && <p className="text-sm text-muted">{j.title}</p>}
                    <div className="mt-2">
                      <SalaryLine
                        salary={salary}
                        rates={fx.rates}
                        hours={c?.hours_per_week ?? DEFAULT_HOURS}
                        minWage={minWageFor(minWages, j)}
                      />
                    </div>
                    <AccommodationLine job={j} className="mt-1 text-sm text-muted" />
                    {j.experience_level && (
                      <p className="mt-1 text-xs text-muted">
                        {stripEmoji(t(`level.${j.experience_level}`))}
                        {j.category ? ` · ${stripEmoji(t(`cat.${j.category}`))}` : ''}
                        {j.subcategory ? ` · ${stripEmoji(t(subKey(j.category, j.subcategory)!))}` : ''}
                      </p>
                    )}
                    <Requirements list={j.requirements} className="mt-2" />
                    <CheckResult check={j.check_result} manual={j.review_manual} status={j.review_status} />
                    {j.pay_score != null && (
                      <p className="mt-2 flex gap-2 text-xs">
                        <span className="rounded-full bg-accent/15 px-2 py-0.5 text-accent">
                          {t('jobs.pay', {
                            score: Math.round(Number(j.pay_score) * 10),
                          })}
                        </span>
                        <span className="rounded-full border border-border px-2 py-0.5 text-muted">
                          {t('jobs.quality', {
                            score: Math.round(Number(j.quality_score ?? 0) * 10),
                          })}
                        </span>
                      </p>
                    )}
                  </Link>
                </ReviewCard>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
