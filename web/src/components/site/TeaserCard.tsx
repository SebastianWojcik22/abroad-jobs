import { minWageLabel } from '@/lib/jobs';
import { salaryView, type SalaryInput } from '@/lib/salary';
import { t } from '@/lib/i18n';
import { minWageView } from '@/components/SalaryLine';

export interface Teaser {
  id: string;
  title: string;
  country: string;
  city: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_period: SalaryInput['period'];
  salary_type: SalaryInput['type'];
  accommodation: string | null;
  experience_level?: string | null;
  category?: string | null;
  min_wage_amount?: number | null;
  min_wage_currency?: string | null;
  min_wage_period?: 'hour' | 'month' | null;
  /** szacunek BFS: górna granica (mediana) i znacznik */
  min_wage_max?: number | null;
  min_wage_estimate?: boolean | null;
  /** źródło szacunku do dopisku */
  min_wage_source?: string | null;
}

const chip = 'inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium';

export function TeaserCard({
  job,
  country,
  rates,
  hours,
}: {
  job: Teaser;
  country?: { flag: string; name_pl: string };
  rates: Record<string, number>;
  hours: number;
}) {
  const sv = salaryView(
    {
      min: job.salary_min != null ? Number(job.salary_min) : null,
      max: job.salary_max != null ? Number(job.salary_max) : null,
      currency: job.salary_currency,
      period: job.salary_period,
      type: job.salary_type,
    },
    rates,
    hours,
  );
  const mw =
    !sv && job.min_wage_amount != null && job.min_wage_currency
      ? minWageView(
          {
            amount: Number(job.min_wage_amount),
            max: job.min_wage_max != null ? Number(job.min_wage_max) : undefined,
            currency: job.min_wage_currency,
            period: job.min_wage_period ?? 'hour',
          },
          rates,
          hours,
        )
      : null;
  const acc = job.accommodation === 'included' ? 'site.accIncluded' : job.accommodation === 'paid' ? 'site.accPaid' : null;
  return (
    <article className="overflow-hidden rounded-3xl border border-border bg-card shadow-[0_1px_2px_rgba(0,0,0,0.04)]">
      <div className="p-4 pb-3">
        <div className="flex items-center justify-between gap-3 text-sm text-muted">
          <span className="truncate">
            <span aria-hidden>{country?.flag ?? '🌍'}</span> {country?.name_pl ?? job.country}
          </span>
          {job.category && job.category !== 'other' && (
            <span className="shrink-0 text-xs">{t(`cat.${job.category}`)}</span>
          )}
        </div>
        <h3 className="mt-1.5 text-[1.0625rem] leading-snug font-semibold">{job.title}</h3>
        {sv ? (
          <p className="mt-2.5 text-2xl font-extrabold tracking-tight text-accent tabular-nums">{sv.text}</p>
        ) : mw ? (
          <div className="mt-2.5">
            <p className="text-xs font-semibold text-muted uppercase">{t('jobs.minWage.badge')}</p>
            <p className="text-2xl font-extrabold tracking-tight text-accent tabular-nums">
              {minWageLabel({ estimate: !!job.min_wage_estimate, source: job.min_wage_source }, mw.text.replace(/^ok\. /, '')).value}
            </p>
            <p className="mt-0.5 text-xs text-muted">{minWageLabel({ estimate: !!job.min_wage_estimate, source: job.min_wage_source }, '').note}</p>
          </div>
        ) : (
          <p className="mt-2.5 text-sm text-muted italic">{t('jobs.noSalary')}</p>
        )}
        {(job.experience_level === 'none' || acc) && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {job.experience_level === 'none' && <span className={`${chip} bg-accent-soft text-accent`}>{t('level.none')}</span>}
            {acc && <span className={`${chip} bg-bg text-fg`}>{t(acc)}</span>}
          </div>
        )}
      </div>
      <p className="border-t border-border bg-bg/60 px-4 py-2.5 text-xs text-muted">{t('site.locked')}</p>
    </article>
  );
}
