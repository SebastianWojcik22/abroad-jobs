import pl from '@locales/pl/common.json';

export type Locale = 'pl';
type Dict = Record<string, string>;

const dictionaries: Record<Locale, Dict> = { pl };

export const DEFAULT_LOCALE: Locale = 'pl';

/** t('login.sent', { email }) – brak klucza zwraca sam klucz, żeby było widać, czego brakuje. */
export function t(key: string, vars?: Record<string, string | number>, locale: Locale = DEFAULT_LOCALE): string {
  const template = dictionaries[locale][key] ?? key;
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (m, name: string) => (name in vars ? String(vars[name]) : m));
}

/** Polska odmiana: plural(5, 'oferta|oferty|ofert') → 'ofert'. */
export function plural(n: number, forms: string): string {
  const [one, few, many] = forms.split('|');
  if (n === 1) return one;
  const d = n % 10;
  const dd = n % 100;
  return d >= 2 && d <= 4 && (dd < 12 || dd > 14) ? (few ?? one) : (many ?? few ?? one);
}
