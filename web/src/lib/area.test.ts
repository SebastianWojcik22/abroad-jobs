import { describe, expect, it } from 'vitest';
import { areaCounts, areaOf, parseArea } from './area';

const known = { CH: { is_europe: true }, AU: { is_europe: false } };

describe('area', () => {
  it('parses only known values', () => {
    expect(parseArea('eu')).toBe('eu');
    expect(parseArea('swiat')).toBe('swiat');
    expect(parseArea('x')).toBeNull();
    expect(parseArea(undefined)).toBeNull();
  });
  it('unknown country counts as Europe', () => {
    expect(areaOf('AU', known)).toBe('swiat');
    expect(areaOf('CH', known)).toBe('eu');
    expect(areaOf('XX', known)).toBe('eu');
  });
  it('sums offers per area', () => {
    expect(
      areaCounts(
        [
          { country: 'CH', offers: '40' },
          { country: 'AU', offers: 5 },
          { country: 'NO', offers: 10 },
        ],
        known,
      ),
    ).toEqual({ eu: 50, swiat: 5 });
  });
});
