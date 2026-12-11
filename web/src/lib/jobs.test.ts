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
