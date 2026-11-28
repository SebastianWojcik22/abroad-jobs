import { salaryView, type SalaryInput } from '@/lib/salary';
import { t } from '@/lib/i18n';

export function SalaryLine({
  salary,
  rates,
  hours,
  big = false,
}: {
  salary: SalaryInput;
  rates: Record<string, number>;
  hours: number;
  big?: boolean;
}) {
  const v = salaryView(salary, rates, hours);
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
