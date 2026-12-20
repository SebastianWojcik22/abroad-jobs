import { describe, expect, it } from 'vitest';
import { floorTo } from '@/lib/round';

describe('floorTo (prawdziwe „ponad X” na stronie)', () => {
  it('zaokrągla zawsze w dół, nigdy w górę', () => {
    expect(floorTo(5125, 500)).toBe(5000);
    expect(floorTo(4999, 500)).toBe(4500);
    expect(floorTo(985, 100)).toBe(900);
    expect(floorTo(100, 100)).toBe(100);
  });
});
