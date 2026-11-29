/**
 * Przeliczanie stawek na walutę marki – lustro engine/app/fx/convert.py (te same zasady):
 * zawsze "ok.", miesięcznie zaokrąglane do 100, godzinowo do 1, kwota oryginalna obok, typ brutto/netto.
 */
export type Period = 'hour' | 'day' | 'week' | 'month' | 'year';

export interface SalaryInput {
  min: number | null;
  max: number | null;
  currency: string | null;
  period: Period | null;
  type: 'gross' | 'net' | 'unknown' | null;
}

export interface SalaryView {
  text: string; // "ok. 13 400 zł/mies. brutto"
  hourly: string | null; // "ok. 77 zł/h"
  original: string; // "17,33 €/h"
  monthlyMin: number;
}

const WEEKS_PER_MONTH = 52 / 12;
const SYMBOL: Record<string, string> = { EUR: '€', PLN: 'zł', GBP: '£', USD: '$' };
const PERIOD_PL: Record<Period, string> = { hour: 'h', day: 'dzień', week: 'tydz.', month: 'mies.', year: 'rok' };
const TYPE_PL = { gross: 'brutto', net: 'netto', unknown: 'brutto/netto nieznane' } as const;

export function toMonthly(amount: number, period: Period, hoursPerWeek: number): number {
  switch (period) {
    case 'hour':
      return amount * hoursPerWeek * WEEKS_PER_MONTH;
    case 'day':
      return amount * (hoursPerWeek / 8) * WEEKS_PER_MONTH;
    case 'week':
      return amount * WEEKS_PER_MONTH;
    case 'month':
      return amount;
    case 'year':
      return amount / 12;
  }
}

const fmtInt = (n: number) => Math.round(n).toLocaleString('pl-PL').replace(/ /g, ' ');
const fmtNum = (n: number) =>
  n.toLocaleString('pl-PL', { minimumFractionDigits: n % 1 ? 2 : 0, maximumFractionDigits: 2 });
const range = (a: number, b: number | null, f: (n: number) => string) =>
  b != null && b !== a ? `${f(a)}–${f(b)}` : f(a);
const round = (n: number, step: number) => Math.round(n / step) * step;

/**
 * @param ratesToPln mapa: ile PLN za 1 jednostkę waluty (NBP). PLN = 1.
 * @param target waluta marki (na razie PLN).
 * Zwraca null, gdy brak danych – UI pokazuje wtedy "stawka do ustalenia".
 */
export function salaryView(
  s: SalaryInput,
  ratesToPln: Record<string, number>,
  hoursPerWeek: number,
  target = 'PLN',
): SalaryView | null {
  if (s.min == null || !s.currency || !s.period) return null;
  const from = s.currency === 'PLN' ? 1 : ratesToPln[s.currency];
  const to = target === 'PLN' ? 1 : ratesToPln[target];
  if (!from || !to) return null;
  const rate = from / to;
  const sym = SYMBOL[target] ?? target;
  const mLo = round(toMonthly(s.min, s.period, hoursPerWeek) * rate, 100);
  const mHi = s.max != null ? round(toMonthly(s.max, s.period, hoursPerWeek) * rate, 100) : null;
  const hLo = (toMonthly(s.min, s.period, hoursPerWeek) / (hoursPerWeek * WEEKS_PER_MONTH)) * rate;
  const hHi = s.max != null ? (toMonthly(s.max, s.period, hoursPerWeek) / (hoursPerWeek * WEEKS_PER_MONTH)) * rate : null;
  const origSym = SYMBOL[s.currency] ?? s.currency;
  return {
    text: `ok. ${range(mLo, mHi, fmtInt)} ${sym}/mies. ${TYPE_PL[s.type ?? 'unknown']}`,
    hourly: `ok. ${range(Math.round(hLo), hHi != null ? Math.round(hHi) : null, fmtInt)} ${sym}/h`,
    original: `${range(s.min, s.max, fmtNum)} ${origSym}/${PERIOD_PL[s.period]}`,
    monthlyMin: mLo,
  };
}
