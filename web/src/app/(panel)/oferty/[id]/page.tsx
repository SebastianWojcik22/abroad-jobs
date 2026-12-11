import Link from 'next/link';
import { JobDescription } from '@/components/JobDescription';
import { notFound } from 'next/navigation';
import { AccommodationLine } from '@/components/AccommodationLine';
import { Card } from '@/components/Card';
import { CheckResult } from '@/components/CheckResult';
import { ReviewButtons } from '@/components/ReviewButtons';
import { Requirements } from '@/components/Requirements';
import { SalaryLine } from '@/components/SalaryLine';
import { getSessionWithRole } from '@/lib/supabase/server';
import { DEFAULT_HOURS, fmtDate, getCountries, getFx, getMinWages, minWageFor, plTitle, summaryText } from '@/lib/jobs';
import { t } from '@/lib/i18n';
import { benefitsText, contractText, deadlineText, scheduleText, startText, type JobFacts } from '@/lib/facts';

export default async function JobDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { supabase, role } = await getSessionWithRole();
  const canEdit = role === 'owner' || role === 'editor';
  const [{ data: j }, fx, countries, minWages] = await Promise.all([
    supabase
      .from('jobs')
      .select('*, source:sources!jobs_primary_source_id_fkey(name, attribution)')
      .eq('id', id)
      .maybeSingle(),
    getFx(supabase),
    getCountries(supabase),
    getMinWages(supabase),
  ]);
  if (!j) notFound();
  const c = countries[j.country];
  const hours = c?.hours_per_week ?? DEFAULT_HOURS;

  return (
    <>
      <Link href="/oferty" className="mb-3 inline-block py-2 text-sm text-accent">
        {t('jobs.back')}
      </Link>
      <p className="text-sm text-muted">
        {c?.flag ?? '🌍'} {c?.name_pl ?? j.country}
        {j.city && j.city !== c?.name_pl ? ` · ${j.city}` : ''}
      </p>
      <h1 className="mt-1 text-2xl leading-tight font-semibold">{plTitle(j)}</h1>
      <p className="mb-3 text-sm text-muted">{plTitle(j) !== j.title ? j.title : ''}</p>

      <Card className="mb-3">
        <SalaryLine
          big
          salary={{
            min: j.salary_min != null ? Number(j.salary_min) : null,
            max: j.salary_max != null ? Number(j.salary_max) : null,
            currency: j.salary_currency,
            period: j.salary_period,
            type: j.salary_type,
          }}
          rates={fx.rates}
          hours={hours}
          minWage={minWageFor(minWages, j)}
        />
        {j.salary_min != null && (
          <p className="mt-2 text-xs text-muted">
            {t('jobs.fxNote', { date: fmtDate(fx.date), hours, country: c?.name_pl ?? j.country })}
          </p>
        )}
        <ul className="mt-3 space-y-1 text-sm">
          <li>
            <AccommodationLine job={j} />
          </li>
          <li className="text-muted">{j.employer_name}</li>
        </ul>
        <dl className="mt-3 grid gap-1.5 text-sm">
          {(
            [
              ['facts.benefits', benefitsText(j.facts as JobFacts)],
              ['facts.schedule', scheduleText(j.facts as JobFacts)],
              ['facts.contract', contractText(j.facts as JobFacts)],
              ['facts.start', startText(j.facts as JobFacts)],
              ['facts.deadline', deadlineText(j.application_deadline)],
            ] as const
          ).map(([k, v]) => (
            <div key={k} className="grid grid-cols-[96px_1fr] gap-2">
              <dt className="text-muted">{t(k)}</dt>
              <dd className={v ? 'font-medium' : 'text-muted'}>{v ?? t('facts.none')}</dd>
            </div>
          ))}
        </dl>
        <Requirements list={j.requirements} className="mt-3" />
        <p className="mt-3 text-sm">
          <span className="block text-xs text-muted">{t('facts.summaryPanel')}</span>
          {summaryText(j) ?? <span className="text-muted">{t('facts.none')}</span>}
        </p>
        {(j.facts as JobFacts | null)?.salary_quote?.t && (
          <p className="mt-3 border-l-2 border-accent pl-3 text-sm">
            <span className="block text-xs text-muted">{t('facts.quote')}</span>„{(j.facts as JobFacts).salary_quote!.t}
            ”
          </p>
        )}
        <CheckResult check={j.check_result} manual={j.review_manual} status={j.review_status} />
      </Card>

      <div className="mb-3">
        <ReviewButtons id={j.id} status={j.review_status} canEdit={canEdit} approveBlocked={j.salary_min == null} />
      </div>

      <a
        href={j.job_url}
        target="_blank"
        rel="noopener noreferrer"
        className="mb-4 flex h-12 items-center justify-center rounded-xl border border-border text-sm font-medium"
      >
        {t('jobs.openOriginal')} ↗
      </a>

      <Card className="mb-3 text-xs text-muted">
        <p>{t('jobs.source', { name: j.source?.name ?? '—' })}</p>
        <p>{t('jobs.found', { date: fmtDate(j.created_at) })}</p>
        <p>{t('jobs.verified', { date: fmtDate(j.last_verified_at) })}</p>
        {j.source?.attribution && <p className="mt-1">{j.source.attribution}</p>}
      </Card>

      {j.description && (
        <details open className="rounded-2xl border border-border bg-card p-4">
          <summary className="cursor-pointer font-medium">{t('jobs.description')}</summary>
          <JobDescription text={j.description} title={j.title} employer={j.employer_name} className="mt-3" />
        </details>
      )}
    </>
  );
}
