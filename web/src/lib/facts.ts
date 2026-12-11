// Fakty z ogłoszenia (silnik: engine/app/facts.py) -> krótkie polskie teksty do karty oferty.
// Czego nie ma w ogłoszeniu – zwracamy null, a karta pokazuje „brak informacji”.
import { t } from '@/lib/i18n';

type Item = { k: string; v?: string | number; y?: number; c?: string };
export type JobFacts = {
  benefits?: Item[];
  schedule?: Item[];
  contract?: Item | null;
  start?: Item | null;
  /** zdanie z ogłoszenia, z którego wzięliśmy stawkę (silnik: app/verify.py); tylko panel, klient widzi opis po polsku */
  salary_quote?: { t: string; src: string } | null;
};

const PER: Record<string, string> = { h: 'h', day: 'dzień', week: 'tydz.' };
const amount = (v: string) => v.replace(/\/(h|day|week)$/, (_, p: string) => `/${PER[p]}`);

const fmtDate = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split('-');
  return y && m && d ? `${d}.${m}.${y}` : iso;
};

export function benefitsText(f: JobFacts | null | undefined): string | null {
  const items = (f?.benefits ?? []).map((b) => {
    if (b.k === 'diet') return b.v ? t('facts.b.dietV', { v: amount(String(b.v)) }) : t('facts.b.diet');
    if (b.k === 'overtime') return b.v ? t('facts.b.overtimeV', { v: String(b.v) }) : t('facts.b.overtime');
    return t(`facts.b.${b.k}`);
  });
  return items.length ? items.join(', ') : null;
}

export function scheduleText(f: JobFacts | null | undefined): string | null {
  const items = (f?.schedule ?? []).map((s) => {
    if (s.k === 'hours') return t('facts.s.hours', { v: String(s.v).replace('.', ',') });
    if (s.k === 'shifts') return t('facts.s.shifts', { v: String(s.v) });
    return t(`facts.s.${s.k}`);
  });
  return items.length ? items.join(', ') : null;
}

export function contractText(f: JobFacts | null | undefined): string | null {
  const c = f?.contract;
  if (!c) return null;
  if (c.k === 'employment') {
    const key = `facts.c.employment.${c.c}`;
    const byCountry = c.c ? t(key) : key;
    return byCountry !== key ? byCountry : t('facts.c.employment');
  }
  return t(`facts.c.${c.k}`);
}

export function startText(f: JobFacts | null | undefined): string | null {
  const s = f?.start;
  if (!s) return null;
  if (s.k === 'asap') return t('facts.st.asap');
  if (s.k === 'date' && s.v) return t('facts.st.date', { d: fmtDate(String(s.v)) });
  if (s.k === 'month' && s.v) return t('facts.st.month', { m: t(`facts.month.${s.v}`), y: String(s.y ?? '') }).trim();
  return null;
}

export const deadlineText = (d: string | null | undefined) => (d ? fmtDate(d) : null);
