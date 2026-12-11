// Opis oferty -> uporządkowane bloki (nagłówek, akapit, lista) do wyświetlenia w szablonie.
// Tekst pochodzi z ogłoszenia 1:1 – tu tylko go porządkujemy, nic nie dopisujemy.

export type DescBlock =
  | { type: 'h'; text: string }
  | { type: 'p'; text: string }
  | { type: 'ul'; items: string[] }
  | { type: 'kv'; rows: [string, string][] };

const BULLET = /^\s*(?:[•·▪◦●✓✔✅☑➤►▶→*]|[-–—](?=\s)|\d{1,2}[.)](?=\s))\s*/u;
const NAV =
  /^(strona główna|oferty pracy|oferty|home|start|jobs|careers|karriere|stellenangebote|vacatures|menu|zurück|back|wróć)$/i;
const REF = /^[A-Z]{2,5}\/\d{2,}(?:\/\d+)*$/;
const DATE = /^\d{1,2}\.\d{1,2}\.\d{4}$/;
const POSTCODE_CITY = /^\d{4,5}\s+\p{L}[\p{L} .'-]*$/u;
// Linie bez treści dla czytelnika (kod strony, adres strony, zastępnik kontaktu – kontakt jest pod przyciskiem).
const NOISE = /^(\[kontakt w oryginale ogłoszenia\]|https?:\/\/\S+|\*)$|-->|<!--/i;
// Koniec treści: formularz, zgody, reklamy innych ofert agencji.
const END =
  /^(wypełnij pola|imię i nazwisko|wyrażam zgodę|\*wyrażam zgodę|skrót „?m ?\/ ?k ?\/ ?n|szukasz innych ofert|\*?więcej przydatnych informacji|oferty? powiązan|sprawdź (też|również) inne oferty)/i;
// Emotki i symbole dekoracyjne z ogłoszeń agencji – profesjonalny opis ich nie potrzebuje.
const EMOJI = /[\p{Extended_Pictographic}\u{1F1E6}-\u{1F1FF}\u{FE0F}\u{200D}\u{20E3}]/gu;
export const stripEmoji = (s: string) =>
  s
    .replace(EMOJI, '')
    .replace(/\s{2,}/g, ' ')
    .trim();

// Nagłówki sekcji ogłoszenia – nigdy nie są etykietą pola w tabelce.
const SECTION =
  /^(co )?(oferujemy|wymagania|wymagamy|obowiązki|zakres|zadania|do (twoich|głównych) zadań|co zyskasz|warunki|benefity|o nas|o firmie|opis|we offer|what we offer|requirements|responsibilities|your tasks|about|wir bieten|aufgaben|dein profil|ihr profil|anforderungen|profil|vi tilbyr|vi erbjuder|krav|arbeidsoppgaver|arbetsuppgifter|wat bieden wij|wat vragen wij|functie|nous offrons|profil recherché|missions|na czym polega|poszukiwane|mile widziane|nice to have|dodatkowym atutem)/i;

const norm = (s: string) =>
  s
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();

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

const DANGLING =
  /\s(programu|programów|systemu|języka|pakietu|w|z|ze|na|do|od|o|i|oraz|przy|dla|jako|of|in|with|and|the|für|mit|und|von)$/i;

/** Stary zapis (bez pustych linii): skleja zdania urwane na pogrubieniu/linku („Pracodawca zapewnia⏎bezpłatne…⏎. Wymagane”). */
function mergeBroken(lines: string[]): string[] {
  const PUNCT = /^[,.;:)\]]/;
  const out: string[] = [];
  lines.forEach((l, i) => {
    const prev = out[out.length - 1];
    const next = lines[i + 1] ?? '';
    // linia od znaku interpunkcji to dalszy ciąg zdania; linia przed taką (z małej litery) to pogrubiony fragment
    const glue =
      prev !== undefined &&
      prev !== '' &&
      l !== '' &&
      !BULLET.test(l) &&
      (PUNCT.test(l) ||
        (PUNCT.test(next) && /^\p{Ll}/u.test(l) && !/[.!?:;]$/.test(prev)) ||
        // „praktyczna znajomość programu⏎Primavera P6” – zdanie urwane na słowie, które wymaga dalszego ciągu
        (DANGLING.test(prev) && l.length <= 40 && !SECTION.test(l) && !/:$/.test(l)));
    if (glue) out[out.length - 1] = `${prev}${PUNCT.test(l) ? '' : ' '}${l}`;
    else out.push(l);
  });
  return out;
}

/** Stary zapis: seria (3+) linii z małej litery bez kropki na końcu to punkty listy, nie jeden akapit. */
function markListRuns(lines: string[]): string[] {
  const item = (l: string) => l.length <= 220 && /^\p{Ll}/u.test(l) && !/[.!?]$/.test(l);
  const out = [...lines];
  for (let i = 0; i < out.length; ) {
    let j = i;
    while (j < out.length && item(out[j])) j++;
    if (j - i >= 3) for (let k = i; k < j; k++) out[k] = `• ${out[k]}`;
    i = Math.max(j, i + 1);
  }
  return out;
}

const cutAtEnd = (lines: string[]) => {
  const i = lines.findIndex((l) => END.test(l.replace(/^[•*\s]+/, '').trim()));
  return i >= 0 ? lines.slice(0, i) : lines;
};

/** „Wynagrodzenie: 17 €” -> etykieta do pogrubienia + reszta. */
export function splitLabel(text: string): [string, string] | null {
  const m = /^([^:.!?]{2,40}):\s+(.+)$/.exec(text);
  return m ? [m[1], m[2]] : null;
}

const isHeading = (l: string, next: string | undefined) =>
  l.length <= 70 &&
  !BULLET.test(l) &&
  (/:$/.test(l) ||
    (SECTION.test(l) && l.length <= 50 && !/[.!?,;]$/.test(l)) ||
    (!/[.!?,;]$/.test(l) && l.length <= 50 && next !== undefined && BULLET.test(next)));

export function parseDescription(text: string | null | undefined, title = '', employer = ''): DescBlock[] {
  if (!text) return [];
  const cleaned = dropLeadingJunk(
    cutAtEnd(text.split('\n'))
      .map((l) => {
        const raw = l.replace(/\s+/g, ' ').trim();
        const clean = stripEmoji(raw);
        return raw && !clean ? null : clean; // linia z samych emotek znika (nie jest pustą linią)
      })
      .filter((l): l is string => l !== null && !NOISE.test(l)),
    title,
    employer,
  );
  const hasBlankLines = cleaned.some((l) => l === '');
  const lines = hasBlankLines ? cleaned : markListRuns(mergeBroken(cleaned));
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
      (after === undefined || after === '' || /^[^•:]{2,30}:/.test(after) || blocks[blocks.length - 1]?.type === 'kv')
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
    if (
      inline &&
      !SECTION.test(inline[1]) &&
      !/[.!?]$/.test(inline[2]) &&
      (lines[i - 1] === undefined || blocks[blocks.length - 1]?.type === 'kv')
    ) {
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
    if (underHeading && l.length <= 220 && (/[,;]$/.test(l) || !/[.!?]$/.test(l.replace(/\)$/, '')))) {
      (list ??= []).push(l);
      return;
    }
    flush();
    underHeading = false;
    const last = blocks[blocks.length - 1];
    // sklejamy tylko zdanie urwane w połowie (następna linia zaczyna się małą literą, cyfrą lub znakiem)
    if (last?.type === 'p' && !/[.!?:]$/.test(last.text) && /^[\p{Ll}\d(,.;)–-]/u.test(l)) last.text += ' ' + l;
    else blocks.push({ type: 'p', text: l });
  });
  flush();
  return blocks;
}
