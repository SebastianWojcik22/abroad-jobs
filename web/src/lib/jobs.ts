import type { SupabaseClient } from "@supabase/supabase-js";
import { DEFAULT_LOCALE, type Locale, t } from "@/lib/i18n";

export type ReviewStatus = "pending" | "approved" | "rejected";
export const REVIEW_TABS: ReviewStatus[] = ["pending", "approved", "rejected"];

export interface CountrySetting {
  country: string;
  name_pl: string;
  flag: string;
  hours_per_week: number;
  showcase_rank?: number | null;
  /** kolor znacznika kraju na stronie (#rrggbb, z panelu) */
  color?: string | null;
  /** obszar dla filtra „Europa / poza Europą” (z panelu) */
  is_europe?: boolean | null;
}

export interface FxSnapshot {
  rates: Record<string, number>;
  date: string | null;
}

/** Najnowszy kurs każdej waluty (PLN za 1 jednostkę). */
export async function getFx(supabase: SupabaseClient): Promise<FxSnapshot> {
  const { data } = await supabase
    .from("fx_rates")
    .select("from_currency, rate, rate_date")
    .eq("to_currency", "PLN")
    .order("rate_date", { ascending: false })
    .limit(200);
  const rates: Record<string, number> = {};
  for (const r of data ?? [])
    if (!(r.from_currency in rates)) rates[r.from_currency] = Number(r.rate);
  return { rates, date: data?.[0]?.rate_date ?? null };
}

export async function getCountries(
  supabase: SupabaseClient,
): Promise<Record<string, CountrySetting>> {
  const cols = "country, name_pl, flag, hours_per_week, showcase_rank, color";
  const full = await supabase
    .from("country_settings")
    .select(`${cols}, is_europe`);
  // strona może wdrożyć się przed migracją z kolumną is_europe – wtedy bez niej (wszystko = Europa)
  const { data } = full.error
    ? await supabase.from("country_settings").select(cols)
    : full;
  return Object.fromEntries(
    (data ?? []).map((c) => [
      c.country,
      { ...c, hours_per_week: Number(c.hours_per_week) },
    ]),
  );
}

export interface MinWage {
  amount: number;
  currency: string;
  period: "hour" | "month";
  /** szacunek z oficjalnej statystyki płac (wage_estimates): amount = 25. centyl, max = mediana */
  max?: number;
  estimate?: boolean;
  /** źródło szacunku do dopisku („urzędu statystycznego Norwegii (SSB, 2025), cały kraj”) */
  source?: string | null;
}

/** Tekst kwoty i dopisek: oficjalne minimum albo szacunek z urzędu statystycznego. */
export const minWageLabel = (w: Pick<MinWage, "estimate" | "source">, value: string) => ({
  value: t(w.estimate ? "jobs.estimate.value" : "jobs.minWage.value", { value }),
  note: t(w.estimate ? "jobs.estimate.note" : "jobs.minWage.note", {
    source: w.source || t("jobs.estimate.sourceDefault"),
  }),
});

/** Oficjalne minimalne stawki branżowe (sector_min_wages), klucz "KRAJ:kategoria". */
export async function getMinWages(
  supabase: SupabaseClient,
): Promise<Record<string, MinWage>> {
  const { data } = await supabase
    .from("sector_min_wages")
    .select("country, category, region, amount, currency, period")
    .eq("is_active", true);
  const { data: est } = await supabase
    .from("wage_estimates")
    .select("country, region, occupation, p25, median, currency, period, source_label")
    .eq("is_active", true);
  return Object.fromEntries([
    ...(data ?? []).map((w) => [
      // ogólnokrajowe: „CH:warehouse”, regionalne (kanton): „CH:warehouse:GE”
      w.region ? `${w.country}:${w.category}:${w.region}` : `${w.country}:${w.category}`,
      { amount: Number(w.amount), currency: w.currency, period: w.period },
    ]),
    // szacunek z urzędu statystycznego: „CH:~93:ZH” (kanton), „CH:~93:” / „NO:~91:” (cały kraj)
    ...(est ?? []).map((e) => [
      `${e.country}:~${e.occupation}:${e.region}`,
      {
        amount: Number(e.p25),
        max: Number(e.median),
        currency: e.currency,
        period: e.period,
        estimate: true,
        source: e.source_label,
      },
    ]),
  ]);
}

/** Szacunek dla oferty z ustaloną grupą zawodu: kanton oferty, potem cały kraj. */
export const estimateFor = (
  map: Record<string, MinWage>,
  j: { country: string; region?: string | null; occupation?: string | null },
): MinWage | undefined =>
  j.occupation
    ? (map[`${j.country}:~${j.occupation}:${j.region ?? ""}`] ?? map[`${j.country}:~${j.occupation}:`])
    : undefined;

/** Minimum branżowe tylko dla ofert bez własnej stawki. */
export const minWageFor = (
  map: Record<string, MinWage>,
  j: {
    country: string;
    category?: string | null;
    region?: string | null;
    occupation?: string | null;
    salary_min?: unknown;
  },
): MinWage | undefined =>
  j.salary_min == null ? (sectorMinWage(map, j) ?? estimateFor(map, j)) : undefined;

/** Minimum branżowe jako dodatek przy ofercie ze stawką (bez szacunków) (porównanie, nigdy zamiast stawki). */
export const sectorMinWage = (
  map: Record<string, MinWage>,
  j: { country: string; category?: string | null; region?: string | null },
): MinWage | undefined =>
  !j.category
    ? undefined
    : ((j.region ? map[`${j.country}:${j.category}:${j.region}`] : undefined) ??
      map[`${j.country}:${j.category}`]);

export const DEFAULT_HOURS = 40;

export const fmtDate = (iso: string | null | undefined) =>
  iso
    ? new Date(iso).toLocaleDateString("pl-PL", {
        day: "numeric",
        month: "short",
        year: "numeric",
      })
    : "—";

const CUR_SYMBOL: Record<string, string> = { EUR: "€", PLN: "zł" };

/** Tytuł do pokazania: polskie tłumaczenie, gdy pasuje do obecnego tytułu źródłowego. */
export function plTitle(j: {
  title: string;
  title_tr?: { pl?: string; src?: string } | null;
}): string {
  const tr = j.title_tr;
  return tr?.pl && tr.src === j.title ? tr.pl : j.title;
}

/** Sekcje opisu oferty w kolejności na karcie (silnik: engine/app/localize.py SECTIONS). */
export const CONTENT_SECTIONS = [
  "duties",
  "requirements",
  "offer",
  "details",
] as const;
export type ContentSection = {
  k: (typeof CONTENT_SECTIONS)[number];
  items: string[];
};
export type LocalContent = {
  title?: string;
  summary?: string;
  sections?: { k: string; items: string[] }[];
  check?: {
    ok?: boolean;
    issues?: string[];
    rounds?: number;
    at?: string;
    checks?: number | null;
    rechecks?: number;
  };
};
type WithContent = { content_tr?: Record<string, unknown> | null };

/** Opis oferty w języku strony z wynikiem kontroli – także niezaliczony (panel). Silnik czyści go po zmianie ogłoszenia. */
export function rawContent(
  j: WithContent,
  locale: Locale = DEFAULT_LOCALE,
): LocalContent | null {
  const v = j.content_tr?.[locale];
  return v && typeof v === "object" ? (v as LocalContent) : null;
}

/** Opis dla klienta: tylko taki, który przeszedł kontrolę; nieznane sekcje i puste punkty pomijamy. */
export function localContent(
  j: WithContent,
  locale: Locale = DEFAULT_LOCALE,
): { summary: string | null; sections: ContentSection[] } | null {
  const loc = rawContent(j, locale);
  // tylko opis po kodzie + dwóch niezależnych kontrolach AI (silnik: localize.content_status)
  const c = loc?.check;
  if (!loc || !c?.ok || ((c.checks ?? 1) < 2 && (c.rechecks ?? 0) < 1))
    return null;
  const sections = CONTENT_SECTIONS.map((k) => {
    const sec = (loc.sections ?? []).find((x) => x?.k === k);
    const items = (sec?.items ?? []).filter(
      (x): x is string => typeof x === "string" && x.trim() !== "",
    );
    return { k, items };
  }).filter((x) => x.items.length > 0);
  const summary =
    typeof loc.summary === "string" && loc.summary.trim()
      ? loc.summary.trim()
      : null;
  return summary || sections.length ? { summary, sections } : null;
}

export function accommodationKey(j: {
  accommodation: string | null;
  accommodation_cost: number | string | null;
  accommodation_currency: string | null;
  accommodation_cost_period: string | null;
}): { key: string; vars?: Record<string, string> } {
  const a = j.accommodation ?? "unknown";
  if (
    a === "paid" &&
    j.accommodation_cost != null &&
    j.accommodation_currency &&
    j.accommodation_cost_period
  ) {
    return {
      key: "jobs.accommodation.paidCost",
      vars: {
        cost: Number(j.accommodation_cost).toLocaleString("pl-PL"),
        currency:
          CUR_SYMBOL[j.accommodation_currency] ?? j.accommodation_currency,
        period: `{period.${j.accommodation_cost_period}}`,
      },
    };
  }
  return { key: `jobs.accommodation.${a}` };
}

/** Numery ofert (jobs.ref) osobnym zapytaniem: gdy kolumny jeszcze nie ma (strona przed migracją),
 *  zwraca pustą mapę zamiast psuć całą listę (23.12.2026). */
export async function getRefs(supabase: SupabaseClient, ids: string[]): Promise<Map<string, number>> {
  if (!ids.length) return new Map();
  const { data, error } = await supabase.from("jobs").select("id, ref").in("id", ids);
  if (error || !data) return new Map();
  return new Map(
    (data as { id: string; ref: number | null }[])
      .filter((r) => r.ref != null)
      .map((r) => [r.id, Number(r.ref)]),
  );
}

/** Oferta po numerze (#12345); null, gdy nie ma takiej albo kolumny. */
export async function findByRef(supabase: SupabaseClient, ref: number): Promise<string | null> {
  const { data, error } = await supabase.from("jobs").select("id").eq("ref", ref).limit(1);
  if (error || !data?.length) return null;
  return (data[0] as { id: string }).id;
}
