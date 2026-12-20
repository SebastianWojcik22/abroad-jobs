import { describe, expect, it } from 'vitest';
import { config } from './proxy';

// Next dopasowuje matcher do całej ścieżki; tu sprawdzamy sam wzorzec.
const pattern = new RegExp(`^${config.matcher[0]}$`);

describe('proxy matcher', () => {
  it('nie przechwytuje Vercel Web Analytics', () => {
    expect(pattern.test('/_vercel/insights/script.js')).toBe(false);
    expect(pattern.test('/_vercel/insights/view')).toBe(false);
  });

  it('nadal chroni panel', () => {
    expect(pattern.test('/oferty')).toBe(true);
    expect(pattern.test('/')).toBe(true);
  });
});
