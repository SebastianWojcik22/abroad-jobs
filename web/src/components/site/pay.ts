import { t } from '@/lib/i18n';
import { salaryView } from '@/lib/salary';
import { minWageView } from '@/components/SalaryLine';
import type { Teaser } from './TeaserCard';

export type Pay = { text: string; kind: 'offer' | 'min' | 'none'; monthly: number | null };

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
      { amount: Number(j.min_wage_amount), currency: j.min_wage_currency, period: j.min_wage_period ?? 'hour' },
      rates,
      hours,
    );
    if (mw) return { text: t('jobs.minWage.value', { value: mw.text.replace(/^ok\. /, '') }), kind: 'min', monthly: mw.monthlyMin };
  }
  return { text: t('jobs.noSalary'), kind: 'none', monthly: null };
}
