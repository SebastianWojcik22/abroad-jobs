import { describe, expect, it } from 'vitest';
import { teaserPay } from './pay';
import type { Teaser } from './TeaserCard';

const base = {
  id: 'x',
  title: 'Pomocnik',
  country: 'CH',
  city: 'Zürich',
  salary_min: null,
  salary_max: null,
  salary_currency: null,
  salary_period: null,
  salary_type: null,
} as unknown as Teaser;
const rates = { CHF: 4.6 };

describe('teaserPay: oferta bez stawki', () => {
  it('oficjalne minimum: „min. …” i dopisek o minimum', () => {
    const p = teaserPay({ ...base, min_wage_amount: 4747, min_wage_currency: 'CHF', min_wage_period: 'month' }, rates, 40);
    expect(p.kind).toBe('min');
    expect(p.text).toMatch(/^min\. /);
    expect(p.note).toMatch(/oficjalne minimum/);
    expect(p.monthly).toBeGreaterThan(20000);
  });
  it('szacunek BFS: „zwykle X–Y”, dopisek o szacunku, do filtra dolna granica', () => {
    const p = teaserPay(
      {
        ...base,
        min_wage_amount: 4929,
        min_wage_max: 5700,
        min_wage_estimate: true,
        min_wage_currency: 'CHF',
        min_wage_period: 'month',
      },
      rates,
      40,
    );
    expect(p.text).toMatch(/^zwykle \d[\d\s ]*–\d[\d\s ]* zł/);
    expect(p.text).not.toMatch(/ok\./);
    expect(p.note).toMatch(/Szacunek/);
    expect(p.monthly).toBe(22700);
    expect(p.note).toMatch(/wg urzędu statystycznego,/); // bez źródła: ogólny dopisek
  });
  it('szacunek SSB (Norwegia): dopisek wymienia źródło z bazy', () => {
    const p = teaserPay(
      {
        ...base,
        country: 'NO',
        min_wage_amount: 40940,
        min_wage_max: 46580,
        min_wage_estimate: true,
        min_wage_source: 'urzędu statystycznego Norwegii (SSB, 2025)',
        min_wage_currency: 'NOK',
        min_wage_period: 'month',
      },
      { NOK: 0.36 },
      37.5,
    );
    expect(p.text).toMatch(/^zwykle /);
    expect(p.note).toMatch(/wg urzędu statystycznego Norwegii \(SSB, 2025\)/);
    expect(p.monthly).toBe(14700);
  });
  it('szacunek CBS (Holandia): stawka godzinowa przeliczona na miesiąc', () => {
    const p = teaserPay(
      {
        ...base,
        country: 'NL',
        min_wage_amount: 24.7,
        min_wage_max: 33.0,
        min_wage_estimate: true,
        min_wage_source: 'urzędu statystycznego Holandii (CBS, 2025)',
        min_wage_currency: 'EUR',
        min_wage_period: 'hour',
      },
      { EUR: 4.25 },
      40,
    );
    expect(p.text).toMatch(/^zwykle .*zł/);
    expect(p.note).toMatch(/Holandii \(CBS, 2025\)/);
    expect(p.monthly).toBe(18200);
  });
});
