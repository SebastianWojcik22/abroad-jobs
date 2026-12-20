import type { SupabaseClient } from '@supabase/supabase-js';
import { PRICE_LABEL } from '@/lib/billing';
import { areaCounts, type Area } from '@/lib/area';

/** Liczby na stronę sprzedażową – wyłącznie agregaty zatwierdzonych ofert z bazy. */
export type SiteStats = {
  approved: number;
  countries: number;
  with_salary: number;
  employers: number;
  acc_included: number;
  no_experience: number;
  new_week: number;
  basic_some: number;
  pro: number;
};

export async function getSiteStats(supabase: SupabaseClient): Promise<SiteStats | null> {
  const { data } = await supabase.rpc('public_site_stats');
  const row = (data as Record<keyof SiteStats, number | string>[] | null)?.[0];
  if (!row) return null;
  const n = (k: keyof SiteStats) => Number(row[k]) || 0;
  return {
    approved: n('approved'),
    countries: n('countries'),
    with_salary: n('with_salary'),
    employers: n('employers'),
    acc_included: n('acc_included'),
    no_experience: n('no_experience'),
    new_week: n('new_week'),
    basic_some: n('basic_some'),
    pro: n('pro'),
  };
}

/** Pracodawcy, od których zbieramy oferty (wszystkie statusy poza odrzuconymi); null, gdy brak funkcji lub danych. */
export async function getEmployersSeen(supabase: SupabaseClient): Promise<number | null> {
  const { data } = await supabase.rpc('public_collect_stats');
  const n = Number((data as { employers_seen: number | string }[] | null)?.[0]?.employers_seen);
  return Number.isFinite(n) && n > 0 ? n : null;
}

export const fmtInt = (n: number) => n.toLocaleString('pl-PL');

/** Cena z etykiety („59 zł/mies.”) – do „mniej niż 2 zł dziennie”. */
export function priceNumber(): number | null {
  const price = Number.parseInt(PRICE_LABEL.replace(/\s/g, ''), 10);
  return Number.isFinite(price) && price > 0 ? price : null;
}

/** Najmniejsza pełna kwota w zł, od której dzienny koszt jest na pewno mniejszy. */
export function dailyBelow(): number | null {
  const price = priceNumber();
  return price ? Math.floor(price / 30) + 1 : null;
}

/** Kraje z zatwierdzonymi ofertami: najpierw wg kolejności z panelu (najpiękniejsze), potem wg liczby ofert. */
export async function getCountryOrder(
  supabase: SupabaseClient,
  known: Record<string, { showcase_rank?: number | null }>,
): Promise<string[]> {
  const { data } = await supabase.rpc('public_country_counts');
  const rows = ((data as { country: string; offers: number | string }[] | null) ?? []).filter((r) => known[r.country]);
  const n = (c: string) => Number(rows.find((r) => r.country === c)?.offers ?? 0);
  const rank = (c: string) => known[c].showcase_rank ?? 1000;
  return rows.map((r) => r.country).sort((a, b) => rank(a) - rank(b) || n(b) - n(a));
}

export type CategoryCount = { category: string; offers: number; acc_included: number; no_experience: number };

export async function getCategoryCounts(supabase: SupabaseClient): Promise<CategoryCount[]> {
  const { data } = await supabase.rpc('public_category_counts');
  return ((data as Record<string, string | number>[] | null) ?? [])
    .map((r) => ({
      category: String(r.category),
      offers: Number(r.offers) || 0,
      acc_included: Number(r.acc_included) || 0,
      no_experience: Number(r.no_experience) || 0,
    }))
    .sort((a, b) => b.offers - a.offers);
}

/** Zatwierdzone oferty w Europie i poza nią (z public_country_counts + country_settings.is_europe). */
export async function getAreaCounts(
  supabase: SupabaseClient,
  known: Record<string, { is_europe?: boolean | null }>,
): Promise<Record<Area, number>> {
  const { data } = await supabase.rpc('public_country_counts');
  return areaCounts((data as { country: string; offers: number | string }[] | null) ?? [], known);
}
