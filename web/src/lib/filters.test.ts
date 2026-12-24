import { describe, expect, it } from 'vitest';
import { needsLanguage, refFromTerm, sortOffers } from './filters';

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

describe('sortOffers z minimum branżowym', () => {
  it('oferta bez stawki staje wg minimum z karty, przed niżej płatnymi', () => {
    const r = sortOffers(
      [
        { id: 'se', monthly: 10500, floor: null, published_at: null },
        { id: 'ch', monthly: null, floor: 19800, published_at: null },
        { id: 'no', monthly: 21000, floor: null, published_at: null },
        { id: 'x', monthly: null, floor: null, published_at: null },
      ],
      'pay',
    );
    expect(r.map((o) => o.id)).toEqual(['no', 'ch', 'se', 'x']);
  });
});

import { parsePay, snapPay } from './filters';

describe('filtr płacy', () => {
  it('dowolna kwota co 500 zł', () => {
    expect(parsePay('5500')).toBe(5500);
    expect(parsePay('5740')).toBe(5500);
    expect(parsePay('0')).toBeNull();
    expect(parsePay('')).toBeNull();
    expect(parsePay('abc')).toBeNull();
    expect(parsePay(undefined)).toBeNull();
    expect(snapPay(999999)).toBe(40000);
    expect(snapPay(-5)).toBe(0);
  });
});

describe('refFromTerm', () => {
  it('rozpoznaje numer oferty w różnych zapisach', () => {
    expect(refFromTerm('12345')).toBe(12345);
    expect(refFromTerm('#12345')).toBe(12345);
    expect(refFromTerm('GBJ-12345')).toBe(12345);
    expect(refFromTerm(' gbj12 ')).toBe(12);
  });
  it('nie myli numeru z nazwą firmy', () => {
    expect(refFromTerm('Lidl')).toBeNull();
    expect(refFromTerm('7-Eleven')).toBeNull();
    expect(refFromTerm('')).toBeNull();
  });
});

describe('needsLanguage (filtr „Bez języka”)', () => {
  it('brak języków = oferta bez języka', () => {
    expect(needsLanguage(null, null)).toBe(false);
    expect(needsLanguage([], ['uprawnienia na wózek'])).toBe(false);
  });
  it('polski nie jest językiem obcym', () => {
    expect(needsLanguage([{ lang: 'polski', level: 'wymagany' }], [])).toBe(false);
  });
  it('każdy inny wymagany język, też „prawdopodobnie” i alternatywa', () => {
    expect(needsLanguage([{ lang: 'szwedzki', level: 'komunikatywny', inferred: true }], [])).toBe(true);
    expect(needsLanguage([{ lang: 'angielski', level: 'wymagany', alt: true }], [])).toBe(true);
  });
  it('etykieta języka z oryginału, gdy pole jest puste', () => {
    expect(needsLanguage(null, ['niemiecki B1'])).toBe(true);
    expect(needsLanguage(null, ['norweski (prawdopodobnie wymagany – praca z klientem)'])).toBe(true);
  });
});
