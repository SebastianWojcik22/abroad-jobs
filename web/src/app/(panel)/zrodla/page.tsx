import { Card, PageTitle } from '@/components/Card';
import { createClient } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';

export default async function SourcesPage() {
  const supabase = await createClient();
  const { data: sources } = await supabase
    .from('sources')
    .select('id, slug, name, country, is_enabled, last_fetched_at, last_error, attribution')
    .order('country');

  return (
    <>
      <PageTitle>{t('sources.title')}</PageTitle>
      <ul className="flex flex-col gap-3">
        {(sources ?? []).map((s) => (
          <li key={s.id}>
            <Card>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-semibold">{s.name}</p>
                  <p className="text-sm text-muted">
                    {s.last_fetched_at
                      ? t('sources.lastFetch', { date: new Date(s.last_fetched_at).toLocaleString('pl-PL') })
                      : t('sources.never')}
                  </p>
                  {s.last_error && <p className="mt-1 text-sm text-red-600">{s.last_error}</p>}
                </div>
                <span
                  className={`shrink-0 rounded-full px-3 py-1 text-xs ${
                    s.is_enabled ? 'bg-accent/15 text-accent' : 'bg-border text-muted'
                  }`}
                >
                  {s.is_enabled ? t('sources.enabled') : t('sources.disabled')}
                </span>
              </div>
            </Card>
          </li>
        ))}
      </ul>
    </>
  );
}
