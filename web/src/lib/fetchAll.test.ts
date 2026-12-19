import { describe, expect, it } from 'vitest';
import { fetchAll, PAGE_ROWS } from './fetchAll';

describe('fetchAll', () => {
  it('pobiera wszystkie wiersze ponad limit 1000 bazy', async () => {
    const rows = Array.from({ length: 2413 }, (_, i) => i);
    const calls: [number, number][] = [];
    const got = await fetchAll(async (from, to) => {
      calls.push([from, to]);
      return { data: rows.slice(from, Math.min(to + 1, from + PAGE_ROWS)), error: null };
    });
    expect(got).toHaveLength(2413);
    expect(calls).toEqual([
      [0, 999],
      [1000, 1999],
      [2000, 2999],
    ]);
  });
});
