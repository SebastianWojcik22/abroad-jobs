// Opis oferty -> uporządkowane bloki (nagłówek, akapit, lista) do wyświetlenia w szablonie.
// Tekst pochodzi z ogłoszenia 1:1 – tu tylko go porządkujemy, nic nie dopisujemy.

export type DescBlock =
  | { type: 'h'; text: string }
  | { type: 'p'; text: string }
  | { type: 'ul'; items: string[] }
  | { type: 'kv'; rows: [string, string][] };

const BULLET = /^\s*(?:[•·▪◦●✓✔✅☑➤►▶→*]|[-–—](?=\s)|\d{1,2}[.)](?=\s))\s*/u;
const NAV = /^(strona główna|oferty pracy|oferty|home|start|jobs|careers|karriere|stellenangebote|vacatures|menu|zurück|back|wróć)$/i;
const REF = /^[A-Z]{2,5}\/\d{2,}(?:\/\d+)*$/;
const DATE = /^\d{1,2}\.\d{1,2}\.\d{4}$/;
const POSTCODE_CITY = /^\d{4,5}\s+\p{L}[\p{L} .'-]*$/u;
// Linie bez treści dla czytelnika (kod strony, adres strony, zastępnik kontaktu – kontakt jest pod przyciskiem).
const NOISE = /^(-->|<!--|\[kontakt w oryginale ogłoszenia\]|https?:\/\/\S+|translation \w+ -->|\*)$/i;

// Nagłówki sekcji ogłoszenia – nigdy nie są etykietą pola w tabelce.
const SECTION =
  /^(co )?(oferujemy|wymagania|wymagamy|obowiązki|zakres|zadania|do (twoich|głównych) zadań|co zyskasz|warunki|benefity|o nas|o firmie|opis|we offer|what we offer|requirements|responsibilities|your tasks|about|wir bieten|aufgaben|dein profil|ihr profil|anforderungen|profil|vi tilbyr|vi erbjuder|krav|arbeidsoppgaver|arbetsuppgifter|wat bieden wij|wat vragen wij|functie|nous offrons|profil recherché|missions|na czym polega|poszukiwane)/i;

const norm = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

/** Usuwa „okruszki” ze strony źródłowej na początku opisu (tytuł strony, menu, numer referencyjny, data). */
function dropLeadingJunk(lines: string[], title: string, employer: string): string[] {
  const t = norm(title);
  const e = norm(employer);
  let i = 0;
  while (i < lines.length && i < 8) {
    const l = lines[i];
    const n = norm(l);
    const junk =
      l === '' ||
      NAV.test(l) ||
      REF.test(l) ||
      DATE.test(l) ||
      POSTCODE_CITY.test(l) ||
      (e.length > 0 && n === e) ||
      (t.length > 0 && (n === t || (n.startsWith(t) && /\s[|–-]\s/.test(l)) || (l.includes(' | ') && n.includes(t))));
    if (!junk) break;
    i++;
  }
  return lines.slice(i);
}

const isHeading = (l: string, next: string | undefined) =>
  l.length <= 70 &&
  !BULLET.test(l) &&
  (/:$/.test(l) || (!/[.!?,;]$/.test(l) && l.length <= 50 && next !== undefined && BULLET.test(next)));

export function parseDescription(text: string | null | undefined, title = '', employer = ''): DescBlock[] {
  if (!text) return [];
  const lines = dropLeadingJunk(
    text
      .split('\n')
      .map((l) => l.replace(/\s+/g, ' ').trim())
      .filter((l) => !NOISE.test(l)),
    title,
    employer,
  );
  const hasBlankLines = lines.some((l) => l === '');
  const blocks: DescBlock[] = [];
  let list: string[] | null = null;
  let underHeading = false; // stary format (bez pustych linii): krótkie linie pod nagłówkiem to punkty
  const flush = () => {
    if (list?.length) blocks.push({ type: 'ul', items: list });
    list = null;
  };
  let skip = -1;
  lines.forEach((l, i) => {
    if (i === skip) return;
    const next0 = lines[i + 1];
    const after = lines[i + 2];
    // „Lokalizacja:” + „Giessen” -> wiersz tabelki (etykieta i krótka wartość, dalej kolejna etykieta lub koniec)
    if (
      /^[^•:]{2,30}:$/.test(l) &&
      !SECTION.test(l) &&
      next0 &&
      next0.length <= 60 &&
      !/:$/.test(next0) &&
      !BULLET.test(next0) &&
      (after === undefined ||
        after === '' ||
        /^[^•:]{2,30}:/.test(after) ||
        blocks[blocks.length - 1]?.type === 'kv')
    ) {
      flush();
      const last = blocks[blocks.length - 1];
      const row: [string, string] = [l.replace(/:$/, ''), next0];
      if (last?.type === 'kv') last.rows.push(row);
      else blocks.push({ type: 'kv', rows: [row] });
      skip = i + 1;
      return;
    }
    // „Stawka: 16.52 € za godzinę” w jednej linii -> też tabelka
    const inline = /^([^•:]{2,30}):\s+(.{1,60})$/.exec(l);
    if (inline && !SECTION.test(inline[1]) && !/[.!?]$/.test(inline[2]) && (lines[i - 1] === undefined || blocks[blocks.length - 1]?.type === 'kv')) {
      flush();
      const last = blocks[blocks.length - 1];
      const row: [string, string] = [inline[1], inline[2]];
      if (last?.type === 'kv') last.rows.push(row);
      else blocks.push({ type: 'kv', rows: [row] });
      return;
    }
    if (l === '') {
      flush();
      underHeading = false;
      return;
    }
    const next = lines.slice(i + 1).find((x) => x !== '');
    if (BULLET.test(l)) {
      const item = l.replace(BULLET, '').trim();
      if (item) (list ??= []).push(item);
      return;
    }
    if (isHeading(l, next)) {
      flush();
      blocks.push({ type: 'h', text: l.replace(/:$/, '') });
      underHeading = !hasBlankLines;
      return;
    }
    if (underHeading && l.length <= 160 && !/[.!?]$/.test(l.replace(/\)$/, ''))) {
      (list ??= []).push(l);
      return;
    }
    flush();
    underHeading = false;
    const last = blocks[blocks.length - 1];
    if (last?.type === 'p' && !hasBlankLines && !/[.!?:]$/.test(last.text)) last.text += ' ' + l;
    else blocks.push({ type: 'p', text: l });
  });
  flush();
  return blocks;
}
