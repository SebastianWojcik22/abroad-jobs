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
}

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
          { amount: Number(job.min_wage_amount), currency: job.min_wage_currency, period: job.min_wage_period ?? 'hour' },
          rates,
          hours,
        )
      : null;
  return (
    <article className="relative overflow-hidden rounded-2xl border border-border bg-card p-4 shadow-sm">
      <p className="text-sm text-muted">
        {country?.flag ?? '🌍'} {country?.name_pl ?? job.country}
      </p>
      <h3 className="mt-0.5 text-lg leading-snug font-semibold">{job.title}</h3>
      {job.experience_level === 'none' && (
        <span className="mt-1 inline-block rounded-full bg-accent/15 px-2 py-0.5 text-xs font-semibold text-accent">
          {t('level.none')}
        </span>
      )}
      {sv ? (
        <p className="mt-2 text-xl font-bold text-accent">{sv.text}</p>
      ) : mw ? (
        <div className="mt-2">
          <p className="text-xl font-bold text-accent">{t('jobs.minWage.value', { value: mw.text.replace(/^ok\. /, '') })}</p>
          <p className="text-xs text-muted">{t('jobs.minWage.note')}</p>
        </div>
      ) : (
        <p className="mt-2 text-sm text-muted italic">{t('jobs.noSalary')}</p>
      )}
      {(job.accommodation === 'included' || job.accommodation === 'paid') && (
        <p className="mt-1 text-sm">🏠 {job.accommodation === 'included' ? 'zakwaterowanie zapewnione' : 'zakwaterowanie płatne'}</p>
      )}
      <div className="relative mt-3 select-none" aria-hidden>
        <div className="space-y-1.5 blur-[5px]">
          <p className="text-sm">Pracodawca: ████████ ███████</p>
          <p className="text-sm">Miasto: {job.city ? '█'.repeat(Math.min(job.city.length, 12)) : '██████'}</p>
          <p className="text-sm">Opis stanowiska, wymagania i link do aplikowania ██████ ████ ███████</p>
        </div>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="rounded-full bg-fg/85 px-3 py-1.5 text-xs font-semibold text-bg">{t('site.locked')}</span>
        </div>
      </div>
    </article>
  );
}
