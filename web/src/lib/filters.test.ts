import { describe, expect, it } from 'vitest';
import { sortOffers } from './filters';

const j = (id: string, monthly: number | null, published_at: string | null = null) => ({ id, monthly, published_at });

describe('sortOffers', () => {
  it('najlepiej płatne: wg kwoty w zł, bez stawki na końcu w kolejności z bazy', () => {
    const r = sortOffers([j('a', 12500), j('x', null), j('b', 14000), j('y', null), j('c', 13000)], 'pay');
    expect(r.map((o) => o.id)).toEqual(['b', 'c', 'a', 'x', 'y']);
  });
  it('najnowsze: wg daty publikacji', () => {
    const r = sortOffers([j('a', 1, '2026-12-01'), j('b', 2, '2026-12-10'), j('c', 3, null)], 'new');
    expect(r.map((o) => o.id)).toEqual(['b', 'a', 'c']);
  });
});
