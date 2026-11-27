import { describe, expect, it } from 'vitest';
import { t } from './i18n';

describe('t()', () => {
  it('zwraca tekst', () => expect(t('nav.jobs')).toBe('Oferty'));
  it('podstawia zmienne', () =>
    expect(t('login.sent', { email: 'a@b.pl' })).toBe('Sprawdź skrzynkę – wysłaliśmy link do a@b.pl.'));
  it('brakujący klucz = klucz', () => expect(t('nie.ma')).toBe('nie.ma'));
  it('brakująca zmienna zostaje', () => expect(t('login.sent')).toContain('{email}'));
});
