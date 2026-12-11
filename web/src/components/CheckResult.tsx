import type { SupabaseClient } from '@supabase/supabase-js';
import Link from 'next/link';
import { Card } from '@/components/Card';
import { t } from '@/lib/i18n';

/** Wynik automatycznej kontroli oferty (silnik: python -m app review / spotcheck). */
export type CheckData = { ok?: boolean; fails?: string[]; at?: string } | null;

const label = (code: string) => {
  const s = t(`check.${code}`);
  return s.startsWith('check.') ? code : s;
};

/** Na karcie oferty w panelu: dlaczego nie zatwierdzona automatycznie (albo że status jest ręczny). */
export function CheckResult({ check, manual, status }: { check: unknown; manual?: boolean | null; status: string }) {
  if (manual) return <p className="mt-2 text-xs text-muted">{t('check.manual')}</p>;
  const c = (check ?? null) as CheckData;
  if (!c) return null;
  const fails = (c.fails ?? []).filter((f) => typeof f === 'string');
  if (!fails.length) {
    return status === 'approved' ? null : (
      <p className="mt-2 text-xs font-medium text-emerald-700 dark:text-emerald-400">✓ {t('check.ok')}</p>
    );
  }
  return (
    <div className="mt-2 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-sm text-amber-900 dark:text-amber-200">
      <p className="font-semibold">{t('check.failed')}</p>
      <ul className="mt-0.5 list-disc pl-5">
        {fails.map((f) => (
          <li key={f}>{label(f)}</li>
        ))}
      </ul>
    </div>
  );
}

type Run = {
  kind: 'auto' | 'spot';
  finished_at: string | null;
  started_at: string;
  stats: Record<string, number | Record<string, number>>;
  items: { id: string; title: string; result: string | string[] }[];
};

const when = (iso: string) =>
  new Date(iso).toLocaleString('pl-PL', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Europe/Warsaw',
  });
const num = (v: unknown) => (typeof v === 'number' ? v : 0);

/** Podsumowanie ostatniej kontroli i nocnego przeglądu (nad listą ofert w panelu). */
export async function CheckSummary({ supabase }: { supabase: SupabaseClient }) {
  const { data } = await supabase
    .from('review_runs')
    .select('kind, started_at, finished_at, stats, items')
    .order('started_at', { ascending: false })
    .limit(10);
  const runs = (data ?? []) as Run[];
  const auto = runs.find((r) => r.kind === 'auto');
  const spot = runs.find((r) => r.kind === 'spot');
  const problems = (spot?.items ?? []).filter((i) => i.result === 'gone' || i.result === 'salary_missing');
  return (
    <Card className="mb-3">
      <p className="text-sm font-semibold">{t('check.title')}</p>
      {!auto && !spot && <p className="mt-1 text-sm text-muted">{t('check.none')}</p>}
      {auto && (
        <p className="mt-1 text-sm">
          {t('check.lastAuto', {
            date: when(auto.finished_at ?? auto.started_at),
            approved: num(auto.stats.approved),
            demoted: num(auto.stats.demoted),
            pending: num(auto.stats.kept_pending),
          })}
        </p>
      )}
      {spot && (
        <p className="mt-1 text-sm">
          {t('check.lastSpot', {
            date: when(spot.finished_at ?? spot.started_at),
            checked: num(spot.stats.checked),
            ok: num(spot.stats.ok),
            bad: problems.length,
          })}
        </p>
      )}
      {problems.length > 0 && (
        <ul className="mt-2 flex flex-col gap-1.5 text-sm">
          {problems.map((p) => (
            <li key={p.id}>
              <Link
                href={`/oferty/${p.id}`}
                className="flex min-h-11 flex-col justify-center rounded-lg border border-border px-3 py-1.5"
              >
                <span className="font-medium">{p.title}</span>
                <span className="text-xs text-muted">{t(`check.spot.${p.result}`)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
