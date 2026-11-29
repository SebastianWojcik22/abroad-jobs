import { Card, PageTitle } from '@/components/Card';
import { fmtDate } from '@/lib/format';
import { getSessionWithRole } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';
import { fetchNow, toggleSource } from './actions';

const ADAPTERS = ['wp_rest', 'jobtech'];

export default async function SourcesPage({ searchParams }: { searchParams: Promise<{ msg?: string; code?: string }> }) {
  const sp = await searchParams;
  const { supabase, role } = await getSessionWithRole();
  const canEdit = role === 'owner' || role === 'editor';
  const [{ data: sources }, { data: runs }] = await Promise.all([
    supabase.from('sources').select('id, slug, name, country, is_enabled, last_fetched_at, last_error, config').order('name'),
    supabase
      .from('ingest_runs')
      .select('id, started_at, status, total_fetched, jobs_created, jobs_updated, errors')
      .order('started_at', { ascending: false })
      .limit(7),
  ]);
  const msg =
    sp.msg === 'started'
      ? t('sources.fetchStarted')
      : sp.msg === 'no-token'
        ? t('sources.fetchNoToken')
        : sp.msg === 'error'
          ? t('sources.fetchError', { message: `HTTP ${sp.code ?? '?'}` })
          : null;

  return (
    <>
      <PageTitle>{t('sources.title')}</PageTitle>
      {canEdit && (
      <form action={fetchNow} className="mb-3">
        <button className="h-14 w-full rounded-xl bg-accent text-base font-semibold text-white active:scale-[0.98] dark:text-black">
          {t('sources.fetchNow')}
        </button>
      </form>
      )}
      {msg && <Card className="mb-3 text-sm">{msg}</Card>}

      <h2 className="mb-2 font-semibold">{t('sources.runs')}</h2>
      <ul className="mb-5 flex flex-col gap-1 text-sm">
        {(runs ?? []).map((r) => (
          <li key={r.id} className="rounded-xl border border-border bg-card px-3 py-2">
            {t(`sources.runStatus.${r.status ?? 'running'}`)}{' '}
            {t('sources.runLine', {
              date: new Date(r.started_at).toLocaleString('pl-PL', { dateStyle: 'short', timeStyle: 'short' }),
              fetched: r.total_fetched ?? 0,
              created: r.jobs_created ?? 0,
              updated: r.jobs_updated ?? 0,
            })}
            {r.errors && <p className="mt-1 text-xs text-red-600">{Object.entries(r.errors).map(([k, v]) => `${k}: ${v}`).join('; ')}</p>}
          </li>
        ))}
      </ul>

      <ul className="flex flex-col gap-3">
        {(sources ?? []).map((s) => {
          const adapter = (s.config as { adapter?: string } | null)?.adapter ?? s.slug.split('_')[0];
          const wired = ADAPTERS.includes(adapter);
          return (
            <li key={s.id}>
              <Card>
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold">{s.name}</p>
                    <p className="text-sm text-muted">
                      {s.last_fetched_at ? t('sources.lastFetch', { date: fmtDate(s.last_fetched_at) }) : t('sources.never')}
                    </p>
                    {!wired && <p className="text-xs text-muted italic">{t('sources.noAdapter')}</p>}
                    {s.last_error && <p className="mt-1 text-sm break-words text-red-600">{s.last_error}</p>}
                  </div>
                  {canEdit ? (
                  <form action={toggleSource} className="shrink-0">
                    <input type="hidden" name="id" value={s.id} />
                    <input type="hidden" name="enabled" value={String(!s.is_enabled)} />
                    <button
                      className={`h-11 min-w-20 rounded-full px-4 text-sm font-medium ${
                        s.is_enabled ? 'bg-accent text-white dark:text-black' : 'border border-border text-muted'
                      }`}
                    >
                      {s.is_enabled ? `● ${t('sources.enabled')}` : `○ ${t('sources.disabled')}`}
                    </button>
                  </form>
                  ) : (
                    <span className="shrink-0 text-sm text-muted">{s.is_enabled ? t('sources.enabled') : t('sources.disabled')}</span>
                  )}
                </div>
              </Card>
            </li>
          );
        })}
      </ul>
    </>
  );
}
