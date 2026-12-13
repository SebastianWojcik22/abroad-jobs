import { minWageLabel } from '@/lib/jobs';
import { salaryView, type SalaryInput } from '@/lib/salary';
import { t } from '@/lib/i18n';
import type { MinWage } from '@/lib/jobs';

export function SalaryLine({
  salary,
  rates,
  hours,
  big = false,
  minWage,
}: {
  salary: SalaryInput;
  rates: Record<string, number>;
  hours: number;
  big?: boolean;
  minWage?: MinWage;
}) {
  const v = salaryView(salary, rates, hours);
  if (!v && minWage) return <MinWageLine minWage={minWage} rates={rates} hours={hours} />;
  if (!v) return <p className="text-sm text-muted italic">{t('jobs.noSalary')}</p>;
  return (
    <div>
      <p className={big ? 'text-xl font-semibold' : 'font-semibold'}>{v.text}</p>
      <p className="text-sm text-muted">
        {v.hourly} · {v.original}
      </p>
    </div>
  );
}

/** Oferta bez stawki: oficjalne minimum w branży, zawsze z dopiskiem, że to nie stawka z ogłoszenia. */
export function MinWageLine({ minWage, rates, hours }: { minWage: MinWage; rates: Record<string, number>; hours: number }) {
  const v = minWageView(minWage, rates, hours);
  if (!v) return <p className="text-sm text-muted italic">{t('jobs.noSalary')}</p>;
  return (
    <div>
      <p className="text-xs font-semibold text-muted uppercase">{t('jobs.minWage.badge')}</p>
      <p className="font-semibold">{minWageLabel(minWage, v.text.replace(/^ok\. /, '')).value}</p>
      <p className="text-xs text-muted">
        {minWageLabel(minWage, '').note} · {v.original}
      </p>
    </div>
  );
}

export const minWageView = (w: MinWage, rates: Record<string, number>, hours: number) =>
  salaryView({ min: w.amount, max: w.max ?? null, currency: w.currency, period: w.period, type: 'gross' }, rates, hours);
