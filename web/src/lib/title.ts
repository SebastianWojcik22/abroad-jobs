// Tytuł oferty do pokazania klientowi: ten sam tekst co w ogłoszeniu, tylko bez śmieci
// (oznaczenia płci, kraj w nawiasie, stawka i miasto doklejone do tytułu, KRZYK WIELKIMI LITERAMI).
// Niczego nie dopisujemy – tylko usuwamy i poprawiamy wielkość liter. Panel pokazuje oryginał.

const COUNTRIES = [
  'Niemcy',
  'Holandia',
  'Belgia',
  'Norwegia',
  'Islandia',
  'Austria',
  'Szwecja',
  'Dania',
  'Finlandia',
  'Szwajcaria',
  'Francja',
  'Irlandia',
  'Czechy',
  'Luksemburg',
  'Wielka Brytania',
  'Norway',
  'Germany',
  'Netherlands',
  'Belgium',
  'Iceland',
  'Sweden',
  'Denmark',
  'Austria',
].join('|');

const COUNTRY_WORD = new RegExp(`^(?:${COUNTRIES})$`, 'i');
const COUNTRY_PAREN = new RegExp(`\\(\\s*(?:${COUNTRIES})\\s*\\)`, 'gi');
const COUNTRY_LEAD = new RegExp(`^(?:${COUNTRIES})\\s*[–—:-]\\s*`, 'i');
const COUNTRY_ANY = new RegExp(`\\s+(?:${COUNTRIES})(?=\\s|$)(?:\\s+20\\d\\d)?`, 'gi');

// (m / k / n), (K/M), (m/w/d), (f/m/d), K/M bez nawiasu
const GENDER_PAREN = /\(\s*[mkwdfhn]\s*\/\s*[mkwdfhn]\s*(?:\/\s*[mkwdfhnx]\s*)?\)/gi;
const GENDER_BARE = /(^|\s)[KkMm]\s*\/\s*[KkMm](?:\s*\/\s*[nNdD])?(?=\s|$|,)/g;

const CUR = '(?:€|eur(?:o)?|nok|sek|dkk|chf|zł|pln)';
const NUM = '\\d[\\d.,\\s]*';
// „od 2.900 € netto/msc”, „17€-19€ brutto/h”, „16,87 € brutto/h”, „17,43€+10%”, „21–24+ € brutto/h”
const MONEY = new RegExp(
  `(?:\\s*\\b(?:od|do|ok\\.?)\\s*)?${NUM}\\s*\\+?\\s*${CUR}?(?:\\s*[-–]\\s*${NUM}\\s*\\+?\\s*${CUR}?)?\\s*\\+?\\s*${CUR}(?:\\s*\\+\\s*\\d+\\s*%)?(?:\\s*(?:brutto|netto))?(?:\\s*\\/\\s*[a-ząćęłńóśźż]+\\.?)?`,
  'gi',
);
const IS_MONEY = new RegExp(`${CUR}|\\b(?:brutto|netto)\\b`, 'i');

// skróty, które zostają wielkimi literami po wyciszeniu KRZYKU
const KEEP_UPPER = new Set(
  'CNC MIG MAG TIG SAW EPT BHP DHL GXO UDT SEP ADR HVAC PV SAP IT HR AGD RTV UPS GLS DPD CV PLC ERP QA QC BI AI UX UI EU LPG CO AS ASA BV B.V. SPA PEM WMS C+E C1+E CE'.split(
    ' ',
  ),
);
const LOWER_ACRONYM = /\b(cnc|mig|mag|tig|ce|lkw)\b/gi;
// krótkie słowa, które w KRZYKU są zwykłymi słowami, a nie skrótami (PL, NO, NL, EN)
const SHORT_WORDS = new Set(
  'do na za od po ze we dla pod nad bez lub ds the and for som til av og med på er du vi de het en van ved fra'.split(
    ' ',
  ),
);
const COMMON_NOUN = /(anie|enie|cja|cji|ość|ości|nia|owy|owa|owe)$/i;

const letters = (s: string) => s.replace(/[^\p{L}]/gu, '');
const isShouting = (s: string) => {
  const l = letters(s);
  return l.length >= 8 && l.replace(/[^\p{Lu}]/gu, '').length / l.length > 0.7;
};
const cap = (s: string) => s.charAt(0).toLocaleUpperCase('pl') + s.slice(1);

/** Jedno słowo bez krzyku: skróty zostają, reszta małymi literami. */
const calm = (w: string, title: boolean) => {
  const bare = letters(w);
  if (KEEP_UPPER.has(w) || /^(?:[A-Z]\.)+$/.test(w) || /\d/.test(w)) return w;
  if (bare.length >= 2 && bare.length <= 3 && !SHORT_WORDS.has(bare.toLowerCase())) return w;
  const low = w.toLocaleLowerCase('pl');
  return title ? low.replace(/(^|[-/])(\p{L})/gu, (_, a: string, b: string) => a + b.toLocaleUpperCase('pl')) : low;
};

/** KRZYK → zdanie. Krótki człon po „–” bez polskich znaków i końcówek rzeczowników to zwykle nazwa firmy: Wielkie Litery. */
function unshout(s: string): string {
  const parts = s.split(/\s+[–—]\s+/);
  return parts
    .map((p, i) => {
      const words = p.split(/\s+/);
      const name =
        i > 0 && words.length <= 3 && !/[ąćęłńóśźż]/i.test(p) && !words.some((w) => COMMON_NOUN.test(letters(w)));
      const out = words.map((w) => calm(w, name)).join(' ');
      return i === 0 ? cap(out) : out;
    })
    .join(' – ');
}

const tidy = (s: string) =>
  s
    .replace(/\s+!+(?=\s|$)/g, '')
    .replace(/\s+/g, ' ')
    .replace(/\(\s*\)/g, '')
    .replace(/\s+([,.!?;:)])/g, '$1')
    .replace(/\(\s+/g, '(')
    .replace(/\s*(?::\)|;\))\s*$/g, '')
    .replace(/^[\s,;:–—/|-]+|[\s,;:–—/|-]+$/g, '')
    .trim();

// człon tytułu przed miastem, który jest regionem („Weißenfels, Sachsen-Anhalt, Niemcy”)
const REGION =
  /anhalt|saksoni|sachsen|bawari|bayern|hesj|hessen|nadreni|westfali|badeni|wirtembergi|turyngi|brandenburgi|meklemburgi|szlezwik|holsztyn|flandri|walloni|walonii|tyrol|styri|karynti|okolice/i;

/** Tytuł bez śmieci + miejsce wycięte z tytułu (gdy oferta nie ma miasta w osobnym polu). */
export function cleanTitle(raw: string | null | undefined): {
  title: string;
  place: string | null;
} {
  const original = (raw ?? '').trim();
  if (!original) return { title: '', place: null };
  let s = original.replace(GENDER_PAREN, ' ').replace(COUNTRY_PAREN, ' ').replace(COUNTRY_LEAD, '');
  let place: string | null = null;

  // „Tytuł (K/M), 600 € netto/tydz., Eindhoven, Holandia[, dopisek]”
  const segs = s.split(/\s*,(?!\d)\s*/).filter(Boolean);
  const ci = segs.findIndex((x, i) => i > 0 && COUNTRY_WORD.test(x.trim()));
  if (ci > 0) {
    const loc = new Set<number>();
    if (ci - 1 > 0 && !IS_MONEY.test(segs[ci - 1])) {
      loc.add(ci - 1);
      if (ci - 2 > 0 && REGION.test(segs[ci - 1]) && !IS_MONEY.test(segs[ci - 2])) loc.add(ci - 2);
    }
    place =
      [...loc]
        .sort((a, b) => a - b)
        .map((i) => segs[i].trim())
        .join(', ') || null;
    const kept = segs.filter((x, i) => i !== ci && !loc.has(i) && !(i > 0 && IS_MONEY.test(x)));
    s = kept.reduce((acc, x) => (/^\(.*\)$/.test(x) ? `${acc} ${x}` : `${acc}, ${x}`));
  } else {
    s = segs.filter((x, i) => i === 0 || !IS_MONEY.test(x)).join(', ');
  }

  s = s.replace(MONEY, ' ').replace(GENDER_BARE, '$1');

  // „Praca spawacz mag Ulm Niemcy 2027” – tytuły pod wyszukiwarkę
  if (/^praca\s+(?:jako\s+)?(?!w\s|na\s|przy\s|od\s|dla\s|z\s|za\s)\p{L}/iu.test(s)) {
    s = s.replace(/^praca\s+(?:jako\s+)?/i, '').replace(COUNTRY_ANY, '');
    s = cap(s.replace(LOWER_ACRONYM, (m) => m.toUpperCase()));
  }
  s = s.replace(new RegExp(`\\s+(?:${COUNTRIES})(?:\\s+20\\d\\d)?\\s*$`, 'i'), '');

  s = tidy(s);
  s = isShouting(s)
    ? unshout(s)
    : s.replace(/[\p{Lu}][\p{Lu}-]{4,}/gu, (w) => (w.includes('-') || !KEEP_UPPER.has(w) ? calm(w, false) : w));
  s = cap(tidy(s));
  return s.length >= 3 ? { title: s, place } : { title: original, place: null };
}

export const displayTitle = (raw: string | null | undefined) => cleanTitle(raw).title;

/** Pracodawca do karty: bez śmieci z tytułu („(M/K)”, „RÓŻNE STANOWISKA”), bez KRZYKU. */
export function displayEmployer(raw: string | null | undefined): string | null {
  const s = (raw ?? '').replace(/\s+/g, ' ').trim();
  if (s.length < 2 || /^\(?\s*[mk]\s*\/\s*[mk]\s*\)?$/i.test(s) || /^różne\b/i.test(s)) return null;
  return isShouting(s)
    ? s
        .split(' ')
        .map((w) => calm(w, true))
        .join(' ')
    : s;
}

/** Miejsce pracy do karty: „Berlin, Niemcy”, bez kodu pocztowego i bez powtarzania kraju. */
export function placeLine(city: string | null | undefined, country: string): string {
  const c = (city ?? '')
    .replace(/^\d{4,5}\s+/, '')
    .replace(/\s+/g, ' ')
    .trim();
  if (!c || c.toLocaleLowerCase('pl') === country.toLocaleLowerCase('pl')) return country;
  if (c.toLocaleLowerCase('pl').includes(country.toLocaleLowerCase('pl'))) return cap(c);
  return `${cap(c)}, ${country}`;
}

/** Samo miasto do karty (kraj pokazuje osobny znacznik): bez kodu pocztowego, null gdy to sam kraj. */
export function cityLabel(city: string | null | undefined, country: string): string | null {
  const c = (city ?? '').replace(/^\d{4,5}\s+/, '').replace(/\s+/g, ' ').trim();
  if (!c || c.toLocaleLowerCase('pl') === country.toLocaleLowerCase('pl')) return null;
  return cap(c);
}
