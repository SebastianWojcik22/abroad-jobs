import { describe, expect, it } from 'vitest';
import { plural, t } from './i18n';

describe('t()', () => {
  it('zwraca tekst', () => expect(t('nav.jobs')).toBe('Oferty'));
  it('podstawia zmienne', () =>
    expect(t('login.sent', { email: 'a@b.pl' })).toContain('na a@b.pl.'));
  it('brakujący klucz = klucz', () => expect(t('nie.ma')).toBe('nie.ma'));
  it('brakująca zmienna zostaje', () => expect(t('login.sent')).toContain('{email}'));
});

describe('plural()', () => {
  const f = 'oferta|oferty|ofert';
  it('1', () => expect(plural(1, f)).toBe('oferta'));
  it('2-4', () => expect([2, 3, 4, 22, 104].map((n) => plural(n, f))).toEqual(Array(5).fill('oferty')));
  it('5+, 12-14, 0', () => expect([0, 5, 11, 12, 14, 25, 112].map((n) => plural(n, f))).toEqual(Array(7).fill('ofert')));
});
