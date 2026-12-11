import { describe, expect, it } from 'vitest';
import { accommodationText } from '@/components/AccommodationLine';
import { plTitle, summaryText } from '@/lib/jobs';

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

describe('plTitle / summaryText', () => {
  it('polski tytuł tylko dla obecnego tytułu źródłowego', () => {
    expect(plTitle({ title: 'Chauffeur', title_tr: { pl: 'Kierowca', src: 'Chauffeur' } })).toBe('Kierowca');
    expect(plTitle({ title: 'Chauffeur CE', title_tr: { pl: 'Kierowca', src: 'Chauffeur' } })).toBe('Chauffeur CE');
  });
  it('podsumowanie w języku strony, bez obcych wersji', () => {
    expect(summaryText({ summary_tr: { src: 'x', pl: ' Kompletowanie zamówień w Raalte. ' } })).toBe(
      'Kompletowanie zamówień w Raalte.',
    );
    expect(summaryText({ summary_tr: { src: 'x', de: 'Kommissionierung' } })).toBeNull();
    expect(summaryText({ summary_tr: null })).toBeNull();
    expect(summaryText({})).toBeNull();
  });
});
