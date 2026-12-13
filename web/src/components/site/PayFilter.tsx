'use client';

import { useState } from 'react';
import { t, plural } from '@/lib/i18n';
import { PAY_MAX, PAY_STEP, snapPay } from '@/lib/filters';

/**
 * Filtr „płaca od”: suwak albo wpisana kwota (co 500 zł, od 0). Zwykły formularz GET –
 * pozostałe filtry idą w ukrytych polach, licznik ofert liczy się na żywo z przekazanych kwot.
 */
export function PayFilter({
  value,
  pays,
  keep,
}: {
  value: number;
  /** kwota zł/mies. każdej oferty pasującej do pozostałych filtrów (z ogłoszenia albo minimum) */
  pays: number[];
  keep: Record<string, string | undefined>;
}) {
  const [v, setV] = useState(value);
  const [typed, setTyped] = useState(String(value || ''));
  const n = pays.filter((p) => p >= v).length;
  const set = (x: number) => {
    const s = snapPay(x);
    setV(s);
    setTyped(s ? String(s) : '');
  };
  return (
    <form action="/premium#oferty" method="get" className="s-pay">
      {Object.entries(keep).map(([k, x]) => (x ? <input key={k} type="hidden" name={k} value={x} /> : null))}
      <label className="s-pay__row">
        <span>{t('premium.f.payMin')}</span>
        <input
          type="number"
          name="placa"
          inputMode="numeric"
          min={0}
          max={PAY_MAX}
          step={PAY_STEP}
          value={typed}
          placeholder="0"
          onChange={(e) => {
            setTyped(e.target.value);
            setV(snapPay(Number(e.target.value)));
          }}
          onBlur={() => set(Number(typed))}
        />
        <span>{t('premium.f.payUnit')}</span>
      </label>
      <input
        type="range"
        className="s-pay__range"
        min={0}
        max={PAY_MAX}
        step={PAY_STEP}
        value={v}
        aria-label={t('premium.f.pay')}
        onChange={(e) => set(Number(e.target.value))}
      />
      <button type="submit" className="s-pay__go" onClick={() => setTyped(v ? String(v) : '')}>
        {t('premium.f.payShow', { n, offers: plural(n, t('site.stat.offers')) })}
      </button>
    </form>
  );
}
