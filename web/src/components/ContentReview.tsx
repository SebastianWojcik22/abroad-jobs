import { t } from '@/lib/i18n';
import { CONTENT_SECTIONS, rawContent } from '@/lib/jobs';

/** Panel: opis oferty w języku strony tak, jak widzi go klient, i wynik jego kontroli (silnik: app/localize.py). */
export function ContentReview({ job }: { job: { content_tr?: Record<string, unknown> | null } }) {
  const c = rawContent(job);
  if (!c) return <p className="mt-3 text-sm text-muted">{t('content.none')}</p>;
  const ok = Boolean(c.check?.ok);
  const issues = (c.check?.issues ?? []).filter((x) => typeof x === 'string');
  return (
    <div className="mt-3 text-sm">
      <span className="block text-xs text-muted">{t('content.panelTitle')}</span>
      {ok ? (
        <p className="text-xs font-medium text-emerald-700 dark:text-emerald-400">
          ✓ {t('content.ok', { n: c.check?.rounds ?? 1 })}
        </p>
      ) : (
        <div className="mt-1 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-amber-900 dark:text-amber-200">
          <p className="font-semibold">{t('content.failed')}</p>
          <ul className="mt-0.5 list-disc pl-5">
            {issues.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </div>
      )}
      {c.title && <p className="mt-2 font-semibold">{c.title}</p>}
      {c.summary && (
        <p className="mt-1">
          <span className="font-medium">{t('facts.summary')}</span> {c.summary}
        </p>
      )}
      {CONTENT_SECTIONS.map((k) => {
        const items = (c.sections ?? []).find((s) => s?.k === k)?.items ?? [];
        return items.length ? (
          <div key={k} className="mt-2">
            <p className="text-xs font-semibold text-muted">{t(`content.${k}`)}</p>
            <ul className="list-disc pl-5">
              {items.map((x, i) => (
                <li key={i}>{x}</li>
              ))}
            </ul>
          </div>
        ) : null;
      })}
    </div>
  );
}
