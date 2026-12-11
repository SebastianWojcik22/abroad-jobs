import { describe, expect, it } from 'vitest';
import { benefitsText, contractText, deadlineText, scheduleText, startText } from './facts';

describe('fakty z ogłoszenia -> tekst karty', () => {
  it('dodatki z kwotą i okresem', () => {
    expect(
      benefitsText({ benefits: [{ k: 'diet', v: '7,50 €/h' }, { k: 'overtime', v: '25%' }, { k: 'meals' }] }),
    ).toBe('dieta 7,50 €/h · nadgodziny +25% · posiłki');
    expect(benefitsText({ benefits: [{ k: 'diet', v: '20 €/day' }] })).toBe('dieta 20 €/dzień');
  });
  it('grafik, umowa, start, termin', () => {
    expect(scheduleText({ schedule: [{ k: 'hours', v: '37.5' }, { k: 'shifts', v: '3' }, { k: 'weekend' }] })).toBe(
      '37,5 h/tydz. · 3 zmiany · praca w weekendy',
    );
    expect(contractText({ contract: { k: 'employment', c: 'DE' } })).toBe('niemiecka umowa o pracę');
    expect(contractText({ contract: { k: 'employment', c: 'XX' } })).toBe('umowa o pracę');
    expect(startText({ start: { k: 'month', v: 1, y: 2027 } })).toBe('od stycznia 2027');
    expect(startText({ start: { k: 'date', v: '2027-02-01' } })).toBe('od 01.02.2027');
    expect(deadlineText('2026-12-20')).toBe('20.12.2026');
  });
  it('brak danych -> null (karta pokaże „brak informacji”)', () => {
    expect(benefitsText(null)).toBeNull();
    expect(scheduleText({ schedule: [] })).toBeNull();
    expect(contractText({ contract: null })).toBeNull();
    expect(startText(undefined)).toBeNull();
  });
});
