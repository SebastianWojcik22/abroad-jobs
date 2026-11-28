import { describe, expect, it } from 'vitest';
import { accommodationText } from '@/components/AccommodationLine';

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
