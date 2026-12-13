import { describe, expect, it } from 'vitest';
import { accommodationText } from '@/components/AccommodationLine';
import { localContent, plTitle, rawContent } from '@/lib/jobs';

describe('accommodationText', () => {
  it('płatne z kosztem tygodniowym', () =>
    expect(
      accommodationText({ accommodation: 'paid', accommodation_cost: '129', accommodation_currency: 'EUR', accommodation_cost_period: 'week' }),
    ).toBe('zakwaterowanie płatne: 129 €/tydz.'));
  it('nieznane', () =>
    expect(
      accommodationText({ accommodation: null, accommodation_cost: null, accommodation_currency: null, accommodation_cost_period: null }),
    ).toBe('zakwaterowanie: brak informacji'));
});

describe('plTitle / localContent', () => {
  it('polski tytuł tylko dla obecnego tytułu źródłowego', () => {
    expect(plTitle({ title: 'Chauffeur', title_tr: { pl: 'Kierowca', src: 'Chauffeur' } })).toBe('Kierowca');
    expect(plTitle({ title: 'Chauffeur CE', title_tr: { pl: 'Kierowca', src: 'Chauffeur' } })).toBe('Chauffeur CE');
  });
  it('klient widzi tylko opis, który przeszedł kontrolę, w języku strony', () => {
    const ok = {
      summary: ' Kompletowanie zamówień w Raalte. ',
      sections: [
        { k: 'offer', items: ['15,90 € brutto/h', ' '] },
        { k: 'duties', items: ['Kompletowanie zamówień'] },
        { k: 'reklama', items: ['x'] },
      ],
      check: { ok: true, checks: 2 },
    };
    expect(localContent({ content_tr: { src: 'x', pl: ok } })).toEqual({
      summary: 'Kompletowanie zamówień w Raalte.',
      sections: [
        { k: 'duties', items: ['Kompletowanie zamówień'] },
        { k: 'offer', items: ['15,90 € brutto/h'] },
      ],
    });
    const failed = { ...ok, check: { ok: false, issues: ['offer: netto zamiast brutto'] } };
    expect(localContent({ content_tr: { src: 'x', pl: failed } })).toBeNull();
    expect(rawContent({ content_tr: { src: 'x', pl: failed } })?.check?.issues).toEqual(['offer: netto zamiast brutto']);
    expect(localContent({ content_tr: { src: 'x', de: ok } })).toBeNull();
    expect(localContent({ content_tr: null })).toBeNull();
  });
});

import { minWageFor as mwFor, type MinWage } from './jobs';

describe('minimum regionalne (kanton)', () => {
  const map: Record<string, MinWage> = {
    'CH:construction': { amount: 4747, currency: 'CHF', period: 'month' },
    'CH:warehouse:GE': { amount: 24.59, currency: 'CHF', period: 'hour' },
  };
  it('najpierw kanton oferty, potem cały kraj', () => {
    expect(mwFor(map, { country: 'CH', category: 'warehouse', region: 'GE', salary_min: null })?.amount).toBe(24.59);
    expect(mwFor(map, { country: 'CH', category: 'warehouse', region: 'ZH', salary_min: null })).toBeUndefined();
    expect(mwFor(map, { country: 'CH', category: 'construction', region: 'GE', salary_min: null })?.amount).toBe(4747);
    expect(mwFor(map, { country: 'CH', category: 'warehouse', region: 'GE', salary_min: 20 })).toBeUndefined();
  });
});

describe('szacunek BFS po minimum', () => {
  const map: Record<string, MinWage> = {
    'CH:construction': { amount: 4747, currency: 'CHF', period: 'month' },
    'CH:~93:ZH': { amount: 4929, max: 5700, currency: 'CHF', period: 'month', estimate: true },
    'CH:~93:': { amount: 4821, max: 5541, currency: 'CHF', period: 'month', estimate: true },
  };
  it('minimum ma pierwszeństwo, potem szacunek z kantonu, potem krajowy', () => {
    expect(mwFor(map, { country: 'CH', category: 'construction', occupation: '93', salary_min: null })?.amount).toBe(4747);
    expect(mwFor(map, { country: 'CH', category: 'other', region: 'ZH', occupation: '93', salary_min: null })?.amount).toBe(4929);
    expect(mwFor(map, { country: 'CH', category: 'other', region: 'TI', occupation: '93', salary_min: null })?.estimate).toBe(true);
    expect(mwFor(map, { country: 'CH', category: 'other', region: 'ZH', occupation: null, salary_min: null })).toBeUndefined();
  });
});
