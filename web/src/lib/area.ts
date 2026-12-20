/** Obszar pracy: Europa albo reszta świata (pole country_settings.is_europe). */
export type Area = 'eu' | 'swiat';
export const AREAS: Area[] = ['eu', 'swiat'];

export const parseArea = (v: string | undefined | null): Area | null =>
  v === 'eu' || v === 'swiat' ? v : null;

/** Kraj bez wpisu w ustawieniach traktujemy jak Europę (wszystkie dotychczasowe kraje są w Europie). */
export const areaOf = (country: string, known: Record<string, { is_europe?: boolean | null }>): Area =>
  known[country]?.is_europe === false ? 'swiat' : 'eu';

export function areaCounts(
  rows: { country: string; offers: number | string }[],
  known: Record<string, { is_europe?: boolean | null }>,
): Record<Area, number> {
  const out: Record<Area, number> = { eu: 0, swiat: 0 };
  for (const r of rows) out[areaOf(r.country, known)] += Number(r.offers) || 0;
  return out;
}
