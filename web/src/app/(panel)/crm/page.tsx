import Link from 'next/link';
import { Card, PageTitle } from '@/components/Card';
import { createClient } from '@/lib/supabase/server';
import { fmtDate } from '@/lib/format';
import { t } from '@/lib/i18n';
import { STATUSES } from '@/lib/crm';

type Status = (typeof STATUSES)[number];
const TABS: Status[] = ['new', 'contacted', 'interested', 'partner', 'declined'];

export default async function CrmPage({ searchParams }: { searchParams: Promise<{ status?: string }> }) {
  const sp = await searchParams;
  const status: Status = TABS.includes(sp.status as Status) ? (sp.status as Status) : 'new';
  const supabase = await createClient();
  const nowIso = new Date().toISOString();
  const [{ data: agencies }, { data: due }] = await Promise.all([
    supabase
      .from('agencies')
      .select('id, name, city, phone, target_countries, next_followup_at, last_contacted_at')
      .eq('partnership_status', status)
      .order('name')
      .limit(200),
    supabase
      .from('agencies')
      .select('id, name, phone, next_followup_at')
      .lte('next_followup_at', nowIso)
      .order('next_followup_at')
      .limit(20),
  ]);

  return (
    <>
      <div className="mb-4 flex items-center justify-between gap-2">
        <PageTitle>{t('crm.title')}</PageTitle>
      </div>
      <nav className="mb-3 grid grid-cols-2 gap-2 text-sm">
        <span className="flex h-11 items-center justify-center rounded-xl bg-accent font-semibold text-white dark:text-black">
          {t('crm.tab.agencies')}
        </span>
        <Link href="/crm/pracodawcy" className="flex h-11 items-center justify-center rounded-xl border border-border bg-card">
          {t('crm.tab.employers')}
        </Link>
      </nav>
      <Link
        href="/crm/nowa"
        className="mb-4 flex h-12 items-center justify-center rounded-xl border border-dashed border-border text-sm font-medium"
      >
        {t('crm.add')}
      </Link>

      {!!due?.length && (
        <Card className="mb-4 border-accent">
          <p className="mb-2 font-semibold">⏰ {t('crm.due', { count: due.length })}</p>
          <ul className="flex flex-col gap-2">
            {due.map((a) => (
              <li key={a.id} className="flex items-center justify-between gap-2">
                <Link href={`/crm/${a.id}`} className="min-w-0 truncate">
                  {a.name}
                </Link>
                {a.phone && (
                  <a href={`tel:${a.phone}`} className="shrink-0 rounded-lg bg-accent px-3 py-2 text-sm text-white dark:text-black">
                    📞
                  </a>
                )}
              </li>
            ))}
          </ul>
        </Card>
      )}

      <nav className="-mx-4 mb-4 flex gap-2 overflow-x-auto px-4 pb-1">
        {TABS.map((s) => (
          <Link
            key={s}
            href={s === 'new' ? '/crm' : `/crm?status=${s}`}
            className={`shrink-0 rounded-full px-4 py-2 text-sm ${
              s === status ? 'bg-accent font-semibold text-white dark:text-black' : 'border border-border bg-card'
            }`}
          >
            {t(`crm.status.${s}`)}
          </Link>
        ))}
      </nav>

      {!agencies?.length ? (
        <Card>
          <p className="text-muted">{t('crm.empty')}</p>
        </Card>
      ) : (
        <ul className="flex flex-col gap-3">
          {agencies.map((a) => (
            <li key={a.id}>
              <Card>
                <div className="flex items-center gap-3">
                  <Link href={`/crm/${a.id}`} className="min-w-0 flex-1">
                    <p className="truncate font-semibold">{a.name}</p>
                    <p className="truncate text-sm text-muted">
                      {[a.city, (a.target_countries ?? []).join(', ')].filter(Boolean).join(' · ') || '—'}
                    </p>
                    {a.next_followup_at && (
                      <p className="text-xs text-muted">{t('crm.nextFollowup', { date: fmtDate(a.next_followup_at) })}</p>
                    )}
                  </Link>
                  {a.phone ? (
                    <a
                      href={`tel:${a.phone}`}
                      aria-label={t('crm.call')}
                      className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-accent text-xl text-white dark:text-black"
                    >
                      📞
                    </a>
                  ) : null}
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
