import type { SupabaseClient } from '@supabase/supabase-js';
import { DEFAULT_LOCALE, type Locale } from '@/lib/i18n';

export type ReviewStatus = 'pending' | 'approved' | 'rejected';
export const REVIEW_TABS: ReviewStatus[] = ['pending', 'approved', 'rejected'];

export interface CountrySetting {
  country: string;
  name_pl: string;
  flag: string;
  hours_per_week: number;
  showcase_rank?: number | null;
  /** kolor znacznika kraju na stronie (#rrggbb, z panelu) */
  color?: string | null;
}

export interface FxSnapshot {
  rates: Record<string, number>;
  date: string | null;
}

/** Najnowszy kurs każdej waluty (PLN za 1 jednostkę). */
export async function getFx(supabase: SupabaseClient): Promise<FxSnapshot> {
  const { data } = await supabase
    .from('fx_rates')
    .select('from_currency, rate, rate_date')
    .eq('to_currency', 'PLN')
    .order('rate_date', { ascending: false })
    .limit(200);
  const rates: Record<string, number> = {};
  for (const r of data ?? []) if (!(r.from_currency in rates)) rates[r.from_currency] = Number(r.rate);
  return { rates, date: data?.[0]?.rate_date ?? null };
}

export async function getCountries(supabase: SupabaseClient): Promise<Record<string, CountrySetting>> {
  const { data } = await supabase
    .from('country_settings')
    .select('country, name_pl, flag, hours_per_week, showcase_rank, color');
  return Object.fromEntries((data ?? []).map((c) => [c.country, { ...c, hours_per_week: Number(c.hours_per_week) }]));
}

export interface MinWage {
  amount: number;
  currency: string;
  period: 'hour' | 'month';
}

/** Oficjalne minimalne stawki branżowe (sector_min_wages), klucz "KRAJ:kategoria". */
export async function getMinWages(supabase: SupabaseClient): Promise<Record<string, MinWage>> {
  const { data } = await supabase
    .from('sector_min_wages')
    .select('country, category, amount, currency, period')
    .eq('is_active', true);
  return Object.fromEntries(
    (data ?? []).map((w) => [
      `${w.country}:${w.category}`,
      { amount: Number(w.amount), currency: w.currency, period: w.period },
    ]),
  );
}

/** Minimum branżowe tylko dla ofert bez własnej stawki. */
export const minWageFor = (
  map: Record<string, MinWage>,
  j: { country: string; category?: string | null; salary_min?: unknown },
): MinWage | undefined => (j.salary_min == null && j.category ? map[`${j.country}:${j.category}`] : undefined);

/** Minimum branżowe jako dodatek przy ofercie ze stawką (porównanie, nigdy zamiast stawki). */
export const sectorMinWage = (
  map: Record<string, MinWage>,
  j: { country: string; category?: string | null },
): MinWage | undefined => (j.category ? map[`${j.country}:${j.category}`] : undefined);

export const DEFAULT_HOURS = 40;

export const fmtDate = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleDateString('pl-PL', { day: 'numeric', month: 'short', year: 'numeric' }) : '—';

const CUR_SYMBOL: Record<string, string> = { EUR: '€', PLN: 'zł' };

/** Tytuł do pokazania: polskie tłumaczenie, gdy pasuje do obecnego tytułu źródłowego. */
export function plTitle(j: { title: string; title_tr?: { pl?: string; src?: string } | null }): string {
  const tr = j.title_tr;
  return tr?.pl && tr.src === j.title ? tr.pl : j.title;
}

/** Krótkie podsumowanie oferty („W skrócie”) w języku strony; silnik czyści je, gdy ogłoszenie się zmieni. */
export function summaryText(
  j: { summary_tr?: Record<string, unknown> | null },
  locale: Locale = DEFAULT_LOCALE,
): string | null {
  const s = j.summary_tr?.[locale];
  return typeof s === 'string' && s.trim() ? s.trim() : null;
}

export function accommodationKey(j: {
  accommodation: string | null;
  accommodation_cost: number | string | null;
  accommodation_currency: string | null;
  accommodation_cost_period: string | null;
}): { key: string; vars?: Record<string, string> } {
  const a = j.accommodation ?? 'unknown';
  if (a === 'paid' && j.accommodation_cost != null && j.accommodation_currency && j.accommodation_cost_period) {
    return {
      key: 'jobs.accommodation.paidCost',
      vars: {
        cost: Number(j.accommodation_cost).toLocaleString('pl-PL'),
        currency: CUR_SYMBOL[j.accommodation_currency] ?? j.accommodation_currency,
        period: `{period.${j.accommodation_cost_period}}`,
      },
    };
  }
  return { key: `jobs.accommodation.${a}` };
}
