import type { CSSProperties } from 'react';

const FALLBACK = '#475569';

/** Zmienna CSS --c z kolorem kraju (z panelu); bez koloru – neutralny łupek. */
export const countryStyle = (color?: string | null): CSSProperties =>
  ({ '--c': color && /^#[0-9a-fA-F]{6}$/.test(color) ? color : FALLBACK }) as CSSProperties;

/** Kolorowy znacznik kraju: flaga + nazwa, każdy kraj w swoim kolorze. */
export function CountryTag({ flag, name, color }: { flag: string; name: string; color?: string | null }) {
  return (
    <span className="s-ctry" style={countryStyle(color)}>
      <span aria-hidden="true">{flag}</span>
      {name}
    </span>
  );
}
