/**
 * Generator treści BEZ LLM: posty dla subskrybentów i szkice rolek z danych oferty.
 * Zasada: każda liczba pochodzi z oferty (job.id zawsze przy treści), przeliczenia z "ok." i datą kursu.
 */
import { salaryView, type SalaryInput } from './salary';

export interface ContentJob {
  id: string;
  title: string;
  description: string | null;
  country: string;
  city: string | null;
  start_date: string | null;
  seasonality: string | null;
  accommodation: string | null;
  accommodation_cost: number | string | null;
  accommodation_currency: string | null;
  accommodation_cost_period: string | null;
  salary: SalaryInput;
  job_url: string;
  apply_url: string | null;
  source_name: string | null;
  pay_score: number | null;
  /** Polski tytuł (title_tr), gdy pasuje do obecnego tytułu źródłowego. */
  title_pl?: string | null;
  /** Polski opis, który przeszedł obie kontrole (content_tr.pl): „W skrócie” i punkty. */
  summary_pl?: string | null;
  duties_pl?: string[];
  offer_pl?: string[];
}

const shownTitle = (j: ContentJob) => (j.title_pl?.trim() || j.title).trim();

/** Opis do posta: sprawdzony polski opis, a gdy go nie ma – skrót oryginału. */
export function postBody(j: ContentJob): string {
  const parts: string[] = [];
  if (j.summary_pl) parts.push(j.summary_pl);
  const list = (label: string, items: string[] | undefined, n: number) => {
    const xs = (items ?? []).slice(0, n);
    if (xs.length) parts.push([label, ...xs.map((x) => `• ${x}`)].join('\n'));
  };
  list('Zadania:', j.duties_pl, 4);
  list('Pracodawca oferuje:', j.offer_pl, 3);
  return parts.length ? parts.join('\n\n') : shortDescription(j.description);
}

export interface CountryInfo {
  name_pl: string;
  flag: string;
  hours_per_week: number;
}

export const CATEGORIES = [
  { key: 'accommodation', label: '🏠 Z zakwaterowaniem' },
  { key: 'winter', label: '❄️ Sezon zimowy' },
  { key: 'summer', label: '☀️ Sezon letni' },
  { key: 'farms', label: '🐄 Farmy' },
  { key: 'fruit', label: '🍓 Zbiory owoców, szklarnie i winnice' },
  { key: 'hotels', label: '🏨 Hotele i restauracje' },
  { key: 'production', label: '🏭 Produkcja i magazyn' },
] as const;
export type CategoryKey = (typeof CATEGORIES)[number]['key'];

const KW: Record<Exclude<CategoryKey, 'accommodation' | 'winter' | 'summer'>, RegExp> = {
  farms: /farm|gospodarstw|hodowl|\bkur\b|kurcz|jaj|zwierz|rolni|bydł|świn|renifer|husky|reindeer/i,
  fruit: /owoc|zbior|zbiera|truskaw|borów|jabł|winn|szklarn|ogrodnic|kwiat|warzyw|fruit|berry|harvest|greenhouse/i,
  hotels: /hotel|restaur|kuchni|kelner|housekeep|pokojow|recepcj|kucharz|barman|sprząt.*hotel|hostel|chef|waiter/i,
  production: /produkc|magazyn|pakow|wózk|operator|montaż|sortow|order\s*picker|reachtruck|ept|linii/i,
};
const WINTER = /zim|narciar|\bski\b|stok|lapon|winter|zorz/i;
const SUMMER = /lato|letni|wakac|summer/i;

export function categorize(j: Pick<ContentJob, 'title' | 'description' | 'seasonality' | 'accommodation'>): CategoryKey[] {
  const text = `${j.title}\n${j.description ?? ''}`;
  const out: CategoryKey[] = [];
  if (j.accommodation === 'included' || j.accommodation === 'paid') out.push('accommodation');
  if (j.seasonality === 'winter' || (!j.seasonality && WINTER.test(j.title))) out.push('winter');
  if (j.seasonality === 'summer' || (!j.seasonality && SUMMER.test(j.title))) out.push('summer');
  for (const [k, rx] of Object.entries(KW)) if (rx.test(j.title) || rx.test(text.slice(0, 1500))) out.push(k as CategoryKey);
  return out;
}

const PERIOD_PL: Record<string, string> = { day: 'dzień', week: 'tydz.', month: 'mies.' };
const CUR: Record<string, string> = { EUR: '€', PLN: 'zł' };

export function accommodationShort(j: ContentJob): string {
  if (j.accommodation === 'included') return 'zakwaterowanie zapewnione';
  if (j.accommodation === 'paid') {
    if (j.accommodation_cost != null && j.accommodation_currency && j.accommodation_cost_period)
      return `zakwaterowanie płatne (${Number(j.accommodation_cost)} ${CUR[j.accommodation_currency] ?? j.accommodation_currency}/${PERIOD_PL[j.accommodation_cost_period] ?? ''})`;
    return 'zakwaterowanie płatne';
  }
  if (j.accommodation === 'not_included') return 'bez zakwaterowania';
  return 'zakwaterowanie: brak informacji';
}

/** Skrót opisu: pomija pierwsze linie z tytułem i polami (Lokalizacja/Stawka…), max ~N znaków, na granicy linii. */
export function shortDescription(desc: string | null, max = 700): string {
  if (!desc) return '';
  const lines = desc.split('\n').map((l) => l.trim()).filter(Boolean);
  const start = lines.findIndex((l) => /zakres|obowiązk|na czym polega|opis stanowiska|duties|responsibilities/i.test(l));
  const body = (start >= 0 ? lines.slice(start) : lines.slice(1)).filter((l) => !/^(lokalizacja|start pracy|stawka|dla par):?$/i.test(l));
  let out = '';
  for (const l of body) {
    if ((out + '\n' + l).length > max) break;
    out += (out ? '\n' : '') + l;
  }
  return out;
}

const fill = (tpl: string, vars: Record<string, string>) => tpl.replace(/\{(\w+)\}/g, (m, k: string) => vars[k] ?? m);

export function buildPost(
  j: ContentJob,
  c: CountryInfo | undefined,
  rates: Record<string, number>,
  fxDate: string | null,
  titleTemplate: string,
): string {
  const hours = c?.hours_per_week ?? 40;
  const sv = salaryView(j.salary, rates, hours);
  const season = j.seasonality === 'winter' ? 'sezon zimowy' : j.seasonality === 'summer' ? 'sezon letni' : '';
  const titleLine = fill(titleTemplate, {
    flag: c?.flag ?? '🌍',
    country: c?.name_pl ?? j.country,
    title: shownTitle(j),
    season,
    salary: sv ? sv.text.replace(/ brutto\/netto nieznane$/, '') : 'stawka do ustalenia',
    accommodation: accommodationShort(j),
    languages: '',
  })
    .replace(/(\s*\|\s*)+$/g, '')
    .replace(/\|\s*\|/g, '|')
    .replace(/\|\s+\|/g, '|');
  const lines = [titleLine, ''];
  const where = [j.city, c?.name_pl].filter(Boolean).join(', ');
  if (where) lines.push(`📍 ${where}${j.start_date ? ` · start ${new Date(j.start_date).toLocaleDateString('pl-PL')}` : ''}`);
  if (sv) {
    lines.push(`💰 ${sv.text} (${sv.original}), ${sv.hourly}`);
    lines.push(`   przeliczenie po kursie NBP z ${fxDate ?? '—'}, przy ${hours} h/tydz.`);
  } else lines.push('💰 stawka do ustalenia z pracodawcą');
  lines.push(`🏠 ${accommodationShort(j)}`);
  const d = postBody(j);
  if (d) lines.push('', d);
  lines.push('', `👉 Aplikuj: ${j.apply_url ?? j.job_url}`);
  if (j.source_name) lines.push(`Źródło: ${j.source_name}`);
  return lines.join('\n');
}

const BROLL: Record<string, string> = {
  farms: 'zwierzęta, poranek na farmie, ręce przy pracy',
  fruit: 'zbiory z bliska, skrzynki pełne owoców, rzędy w szklarni',
  hotels: 'hotel z zewnątrz, kuchnia w ruchu, krajobraz kurortu',
  production: 'hala produkcyjna, wózek widłowy, holenderskie miasteczko/rowery',
  winter: 'zorza, śnieg, sanie z psami, stok narciarski',
  summer: 'słońce, pola, wieczór po pracy',
  accommodation: 'wnętrze kwatery, pokój, wspólna kuchnia',
};

export function buildReel(j: ContentJob, c: CountryInfo | undefined, rates: Record<string, number>) {
  const sv = salaryView(j.salary, rates, c?.hours_per_week ?? 40);
  if (!sv) return null; // rolka bez liczby z oferty nie powstaje
  const cats = categorize(j);
  const short = shownTitle(j).replace(/\s*\((m\/k|k\/m)\)/gi, '').replace(/\s*[–-]\s*praca w .+$/i, '').trim();
  const monthly = sv.text.match(/ok\. ([\d\s–]+) zł/)?.[1]?.trim() ?? '';
  return {
    jobId: j.id,
    hook: `Poszukiwani pracownicy: ${short}${c ? ` (${c.name_pl})` : ''}\nWynagrodzenie około ${monthly} zł miesięcznie`,
    caption: [
      `${c?.flag ?? '🌍'} ${short}${j.city ? `, ${j.city}` : ''}`,
      `💰 ${sv.text} (${sv.original})`,
      `🏠 ${accommodationShort(j)}`,
      '',
      'Pełna oferta i link do aplikowania w subskrypcji 👉 link w bio',
    ].join('\n'),
    hashtags: ['#pracazagranica', `#praca${(c?.name_pl ?? '').toLowerCase().replace(/\s/g, '')}`, '#pracasezonowa', '#emigracja', '#zarobki'].filter((h) => h !== '#praca'),
    broll: cats.map((k) => BROLL[k]).filter(Boolean).join('; ') || 'miejsce pracy, okolica, ludzie przy pracy',
  };
}

/** Kwota miesięczna z oferty („13 400” albo „12 000–14 000”) – tylko gdy oferta podaje stawkę. */
function monthlyPln(j: ContentJob, c: CountryInfo | undefined, rates: Record<string, number>): string | null {
  const sv = salaryView(j.salary, rates, c?.hours_per_week ?? 40);
  return sv?.text.match(/ok\. ([\d\s–]+) zł/)?.[1]?.trim() ?? null;
}

/** Post do grup na Facebooku: jedna oferta, liczby z oferty, link do naszej strony (nie do źródła – to treść płatna). */
export function buildFacebook(j: ContentJob, c: CountryInfo | undefined, rates: Record<string, number>, site: string) {
  const monthly = monthlyPln(j, c, rates);
  if (!monthly) return null;
  const lines = [
    `${c?.flag ?? '🌍'} ${shownTitle(j)} – ${c?.name_pl ?? j.country}${j.city ? `, ${j.city}` : ''}`,
    `💰 ok. ${monthly} zł miesięcznie (stawka z ogłoszenia, przeliczona po kursie NBP)`,
    `🏠 ${accommodationShort(j)}`,
  ];
  if (j.summary_pl) lines.push('', j.summary_pl);
  lines.push('', `Sprawdzone, legalne oferty pracy za granicą po polsku 👉 ${site}/pl`);
  return { jobId: j.id, text: lines.join('\n') };
}

/** Zestawienie dnia (grupy FB, relacje): najlepiej płatne oferty, każda linijka z jednej oferty. */
export function buildDigest(
  jobs: ContentJob[],
  ctry: (code: string) => CountryInfo | undefined,
  rates: Record<string, number>,
  site: string,
  n = 5,
) {
  const rows = jobs
    .map((j) => ({ j, m: monthlyPln(j, ctry(j.country), rates) }))
    .filter((x): x is { j: ContentJob; m: string } => !!x.m)
    .slice(0, n);
  if (!rows.length) return null;
  const lines = [`🔥 ${rows.length} sprawdzonych ofert pracy za granicą na dziś`, ''];
  rows.forEach(({ j, m }, i) => {
    const c = ctry(j.country);
    lines.push(`${i + 1}. ${c?.flag ?? '🌍'} ${shownTitle(j)} – ok. ${m} zł/mies.`);
  });
  lines.push('', `Kwoty ze stawek w ogłoszeniach, przeliczone po kursie NBP. Wszystkie oferty 👉 ${site}/pl`);
  return { jobIds: rows.map((r) => r.j.id), text: lines.join('\n') };
}
