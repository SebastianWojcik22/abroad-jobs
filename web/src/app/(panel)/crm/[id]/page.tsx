import Link from 'next/link';
import { notFound } from 'next/navigation';
import { AgencyForm } from '@/components/AgencyForm';
import { Card } from '@/components/Card';
import { primaryBtn } from '@/components/Field';
import { createClient } from '@/lib/supabase/server';
import { fmtDate } from '@/lib/format';
import { t } from '@/lib/i18n';
import { STATUSES } from '@/lib/crm';
import { logContact, updateAgency } from '../actions';

const inputCls = 'rounded-xl border border-border bg-bg px-3 text-base text-fg outline-none focus:border-accent';

export default async function AgencyPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const supabase = await createClient();
  const [{ data: a }, { data: history }] = await Promise.all([
    supabase.from('agencies').select('*').eq('id', id).maybeSingle(),
    supabase
      .from('outreach')
      .select('id, channel, summary, next_step, reminder_at, created_at')
      .eq('agency_id', id)
      .order('created_at', { ascending: false })
      .limit(50),
  ]);
  if (!a) notFound();

  return (
    <>
      <Link href="/crm" className="mb-3 inline-block py-2 text-sm text-accent">
        {t('crm.back')}
      </Link>
      <h1 className="text-2xl leading-tight font-semibold">{a.name}</h1>
      <p className="mb-3 text-sm text-muted">
        {t(`crm.status.${a.partnership_status}`)}
        {a.city ? ` · ${a.city}` : ''}
        {a.kraz_id ? ` · ${t('crm.source.kraz', { id: a.kraz_id })}` : ''}
      </p>

      {a.phone ? (
        <a href={`tel:${a.phone}`} className={`${primaryBtn} mb-3 flex items-center justify-center`}>
          {t('crm.call')} · {a.phone}
        </a>
      ) : (
        <p className="mb-3 text-sm text-muted italic">{t('crm.noPhone')}</p>
      )}
      <div className="mb-4 grid grid-cols-2 gap-2 text-sm">
        {a.website_url && (
          <a href={a.website_url} target="_blank" rel="noopener noreferrer" className="flex h-11 items-center justify-center rounded-xl border border-border">
            {t('crm.website')}
          </a>
        )}
        {a.offers_url && (
          <a href={a.offers_url} target="_blank" rel="noopener noreferrer" className="flex h-11 items-center justify-center rounded-xl border border-border">
            {t('crm.offers')}
          </a>
        )}
      </div>

      <Card className="mb-4">
        <h2 className="mb-3 font-semibold">{t('crm.logTitle')}</h2>
        <form action={logContact} className="flex flex-col gap-3">
          <input type="hidden" name="id" value={a.id} />
          <label className="flex flex-col gap-1 text-sm text-muted">
            {t('crm.log.summary')}
            <textarea name="summary" required rows={3} className={`${inputCls} py-2`} />
          </label>
          <label className="flex flex-col gap-1 text-sm text-muted">
            {t('crm.log.nextStep')}
            <input name="next_step" className={`${inputCls} h-12`} />
          </label>
          <div className="grid grid-cols-2 gap-2">
            <label className="flex flex-col gap-1 text-sm text-muted">
              {t('crm.log.reminder')}
              <input type="date" name="reminder" className={`${inputCls} h-12`} />
            </label>
            <label className="flex flex-col gap-1 text-sm text-muted">
              {t('crm.log.channel')}
              <select name="channel" defaultValue="phone" className={`${inputCls} h-12`}>
                {['phone', 'email', 'whatsapp', 'other'].map((c) => (
                  <option key={c} value={c}>
                    {t(`crm.channel.${c}`)}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <label className="flex flex-col gap-1 text-sm text-muted">
            {t('crm.log.status')}
            <select name="status" defaultValue={a.partnership_status === 'new' ? 'contacted' : a.partnership_status} className={`${inputCls} h-12`}>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`crm.status.${s}`)}
                </option>
              ))}
            </select>
          </label>
          <button className={primaryBtn}>{t('crm.log.save')}</button>
        </form>
      </Card>

      <h2 className="mb-2 font-semibold">{t('crm.history')}</h2>
      {a.last_contacted_at && <p className="mb-2 text-sm text-muted">{t('crm.lastContact', { date: fmtDate(a.last_contacted_at) })}</p>}
      {!history?.length ? (
        <p className="mb-4 text-sm text-muted">{t('crm.historyEmpty')}</p>
      ) : (
        <ul className="mb-4 flex flex-col gap-2">
          {history.map((h) => (
            <li key={h.id}>
              <Card>
                <p className="text-xs text-muted">
                  {fmtDate(h.created_at)} · {t(`crm.channel.${h.channel}`)}
                </p>
                <p className="mt-1 text-sm whitespace-pre-line">{h.summary}</p>
                {h.next_step && <p className="mt-1 text-sm text-muted">→ {h.next_step}</p>}
              </Card>
            </li>
          ))}
        </ul>
      )}

      <details className="rounded-2xl border border-border bg-card p-4">
        <summary className="cursor-pointer font-medium">{t('crm.edit')}</summary>
        <div className="mt-3">
          <AgencyForm agency={a} action={updateAgency} />
        </div>
      </details>
    </>
  );
}
