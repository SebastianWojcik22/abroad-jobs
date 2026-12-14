import { minWageLabel } from '@/lib/jobs';
import { t } from '@/lib/i18n';
import { salaryView } from '@/lib/salary';
import { minWageView } from '@/components/SalaryLine';
import type { Teaser } from './TeaserCard';

export type Pay = { text: string; kind: 'offer' | 'min' | 'none'; monthly: number | null; note?: string };

/** Stawka z ogłoszenia w zł; bez niej oficjalne minimum branżowe (oznaczone), inaczej brak. */
export function teaserPay(j: Teaser, rates: Record<string, number>, hours: number): Pay {
  const sv = salaryView(
    {
      min: j.salary_min != null ? Number(j.salary_min) : null,
      max: j.salary_max != null ? Number(j.salary_max) : null,
      currency: j.salary_currency,
      period: j.salary_period,
      type: j.salary_type,
    },
    rates,
    hours,
  );
  if (sv) return { text: sv.text, kind: 'offer', monthly: sv.monthlyMin };
  if (j.min_wage_amount != null && j.min_wage_currency) {
    const mw = minWageView(
      {
        amount: Number(j.min_wage_amount),
        max: j.min_wage_max != null ? Number(j.min_wage_max) : undefined,
        currency: j.min_wage_currency,
        period: j.min_wage_period ?? 'hour',
      },
      rates,
      hours,
    );
    if (mw) {
      const l = minWageLabel({ estimate: !!j.min_wage_estimate, source: j.min_wage_source }, mw.text.replace(/^ok\. /, ''));
      return { text: l.value, kind: 'min', monthly: mw.monthlyMin, note: l.note };
    }
  }
  return { text: t('jobs.noSalary'), kind: 'none', monthly: null };
}
