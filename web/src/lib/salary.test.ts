import { describe, expect, it } from 'vitest';
import { salaryView, toMonthly } from './salary';

const RATES = { EUR: 4.4673, SEK: 0.3993 };

describe('salaryView', () => {
  it('EUR/h -> PLN, zgodnie z silnikiem', () => {
    const v = salaryView({ min: 17.33, max: null, currency: 'EUR', period: 'hour', type: 'gross' }, RATES, 40)!;
    // 17.33 * 40 * 52/12 * 4.4673 = 13 419 -> 13 400
    expect(v.text).toBe('ok. 13 400 zł/mies. brutto');
    expect(v.hourly).toBe('ok. 77 zł/h');
    expect(v.original).toBe('17,33 €/h');
  });
  it('widełki miesięczne', () => {
    const v = salaryView({ min: 4500, max: 4750, currency: 'EUR', period: 'month', type: 'unknown' }, RATES, 40)!;
    expect(v.text).toBe('ok. 20 100–21 200 zł/mies. brutto/netto nieznane');
    expect(v.original).toBe('4500–4750 €/mies.');
  });
  it('brak danych lub kursu = null (nie zgadujemy)', () => {
    expect(salaryView({ min: null, max: null, currency: 'EUR', period: 'hour', type: null }, RATES, 40)).toBeNull();
    expect(salaryView({ min: 10, max: null, currency: 'XYZ', period: 'hour', type: null }, RATES, 40)).toBeNull();
    expect(salaryView({ min: 10, max: null, currency: 'EUR', period: null, type: null }, RATES, 40)).toBeNull();
  });
  it('toMonthly', () => {
    expect(toMonthly(1200, 'year', 40)).toBe(100);
    expect(toMonthly(100, 'week', 40)).toBeCloseTo(433.33, 1);
  });
});
