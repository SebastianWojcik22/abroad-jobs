export const LEVELS = ['none', 'some', 'specialist'] as const;
export type Level = (typeof LEVELS)[number];
export const CATS = [
  'warehouse',
  'production',
  'harvest',
  'fish',
  'hospitality',
  'cleaning',
  'construction',
  'transport',
  'care',
  'other',
] as const;
export type Cat = (typeof CATS)[number];

export const parseLevel = (v?: string): Level | null => (LEVELS.includes(v as Level) ? (v as Level) : null);
export const parseCat = (v?: string): Cat | null => (CATS.includes(v as Cat) ? (v as Cat) : null);

// Sekcja „Specjaliści”: IT, inżynieria, biuro i finanse, sprzedaż i marketing, zdrowie, kierownictwo.
export const SEGMENTS = ['basic', 'pro'] as const;
export type Segment = (typeof SEGMENTS)[number];
export const PRO_CATS = ['it', 'trades', 'engineering', 'office', 'sales', 'health', 'education', 'management'] as const;
// Poziomy w sekcji „Bez doświadczenia” (fachowcy są w „Specjalistyczne” → Fachowcy).
export const BASIC_LEVELS = ['none', 'some'] as const;
export type ProCat = (typeof PRO_CATS)[number];
export const IT_SUBS = ['dev', 'data', 'devops', 'support', 'qa', 'security', 'product'] as const;
export type ItSub = (typeof IT_SUBS)[number];
export const SORTS = ['pay', 'new'] as const;
export type Sort = (typeof SORTS)[number];
export const ALL_CATS = [...CATS, ...PRO_CATS] as const;

const pick = <T extends string>(list: readonly T[], v?: string): T | null => (list.includes(v as T) ? (v as T) : null);
export const parseSegment = (v?: string): Segment => pick(SEGMENTS, v) ?? 'basic';
export const parseProCat = (v?: string): ProCat | null => pick(PRO_CATS, v);
export const parseItSub = (v?: string): ItSub | null => pick(IT_SUBS, v);
export const parseSort = (v?: string): Sort => pick(SORTS, v) ?? 'pay';
export const parseAnyCat = (v?: string) => pick(ALL_CATS, v);

// Wielokrotny wybór z adresu: "it,office" -> ['it', 'office'] (tylko znane wartości).
export const parseList = <T extends string>(list: readonly T[], v?: string): T[] =>
  (v ?? '').split(',').filter((x): x is T => list.includes(x as T));
export const toggle = <T extends string>(arr: readonly T[], v: T): T[] =>
  arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v];

/** Etykieta podkategorii: specjalizacja IT albo branża fachowca (budowa, produkcja…). */
export const subKey = (category: string | null, sub: string | null): string | null =>
  !sub ? null : category === 'trades' ? `cat.${sub}` : `sub.${sub}`;

/**
 * Kolejność ofert w strefie klienta. „pay”: wg kwoty miesięcznej w zł, którą klient widzi na karcie
 * (oferty bez stawki na końcu, w kolejności z bazy). „new”: najnowsze najpierw.
 */
export function sortOffers<
  T extends { monthly: number | null; floor?: number | null; published_at: string | null },
>(list: readonly T[], sort: Sort): T[] {
  const out = [...list];
  // „najlepiej płatne”: kwota z ogłoszenia, a bez niej minimum branżowe z karty
  const pay = (j: T) => j.monthly ?? j.floor ?? -1;
  if (sort === 'new') out.sort((a, b) => (b.published_at ?? '').localeCompare(a.published_at ?? ''));
  else out.sort((a, b) => pay(b) - pay(a));
  return out;
}

/** Filtr „płaca od” na stronie ofert: zł/mies. (kwota z ogłoszenia albo minimum branżowe pokazane na karcie). */
export const PAY_STEP = 500;
export const PAY_MAX = 40000;
/** Dowolna kwota → najbliższe 500 zł w dół, w zakresie 0–PAY_MAX. */
export const snapPay = (n: number): number =>
  Number.isFinite(n) ? Math.min(PAY_MAX, Math.max(0, Math.floor(n / PAY_STEP) * PAY_STEP)) : 0;
/** ?placa=5500 → 5500; 0, puste i śmieci → brak filtra. */
export const parsePay = (v?: string): number | null => {
  const n = snapPay(Number(v));
  return n > 0 ? n : null;
};

/** Numer oferty z wyszukiwarki panelu: „12345”, „#12345” albo „GBJ-12345” (kolumna jobs.ref). */
export function refFromTerm(term: string): number | null {
  const m = /^(?:#|gbj-?)?\s*(\d{1,12})$/i.exec(term.trim());
  return m ? Number(m[1]) : null;
}

/**
 * Filtr „Bez języka” (24.12.2026): oferta, w której nie ma żadnego wymaganego języka poza polskim.
 * Liczy się każdy wpis w languages_required (też „prawdopodobnie wymagany” i „angielski lub niemiecki”)
 * oraz etykieta języka w wymaganiach z oryginału – „mile widziany” język do żadnego z nich nie trafia.
 */
const LANG_LABEL =
  /^(niemiecki|angielski|niderlandzki|norweski|szwedzki|duński|skandynawski|francuski|islandzki|fiński|włoski|hiszpański)\b/;
export function needsLanguage(langs: unknown, reqs: readonly string[] | null | undefined): boolean {
  const list = Array.isArray(langs) ? langs : [];
  const fromField = list.some((x) => {
    const lang = x && typeof x === 'object' ? String((x as { lang?: unknown }).lang ?? '') : '';
    return lang !== '' && !lang.toLowerCase().startsWith('polsk');
  });
  return fromField || (reqs ?? []).some((r) => LANG_LABEL.test(r));
}
