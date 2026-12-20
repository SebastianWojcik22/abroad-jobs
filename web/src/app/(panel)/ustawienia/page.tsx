import { Card, PageTitle } from '@/components/Card';
import { SetPin } from '@/components/SetPin';
import { getSessionWithRole } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';
import { logout } from '../actions';
import { saveCountry } from './actions';

const inp = 'h-11 w-full rounded-lg border border-border bg-bg px-2 text-base text-fg outline-none focus:border-accent';

export default async function SettingsPage() {
  const { supabase, user, role } = await getSessionWithRole();
  const [{ data: countries }, { data: brand }] = await Promise.all([
    supabase.from('country_settings').select('country, name_pl, flag, currency, hours_per_week, hours_assumption_note, showcase_rank, color, is_europe').order('name_pl'),
    supabase
      .from('brands')
      .select('id, slug, brand_pay_thresholds(country, monthly_pln_min, monthly_pln_target, monthly_pln_max, accommodation_bonus, meals_bonus)')
      .eq('slug', 'pl')
      .maybeSingle(),
  ]);
  const th = Object.fromEntries((brand?.brand_pay_thresholds ?? []).map((r) => [r.country, r]));
  const canEdit = role === 'owner' || role === 'editor';
  const rows = [
    ...(countries ?? []).map((c) => ({ ...c, key: c.country, label: `${c.flag} ${c.name_pl}` })),
    { key: '*', country: '*', label: t('settings.default'), hours_per_week: null, hours_assumption_note: null, currency: '', showcase_rank: null, color: null, is_europe: true },
  ];
  const def = th['*'];

  return (
    <>
      <PageTitle>{t('settings.title')}</PageTitle>
      <Card className="mb-4">
        <p className="text-sm text-muted">{user?.email}</p>
        <p>{t('settings.role', { role: t(`role.${role}`) })}</p>
        {role === 'owner' && <SetPin />}
        <form action={logout} className="mt-3">
          <button className="h-12 w-full rounded-xl border border-border">{t('auth.logout')}</button>
        </form>
      </Card>

      <h2 className="mb-1 font-semibold">{t('settings.countries')}</h2>
      <p className="mb-3 text-xs text-muted">{t('settings.countriesHelp')}</p>
      {def && (
        <p className="mb-3 text-xs text-muted">
          {t('settings.bonuses', { acc: Number(def.accommodation_bonus), meals: Number(def.meals_bonus) })}
        </p>
      )}
      <ul className="flex flex-col gap-2">
        {rows.map((c) => {
          const r = th[c.key];
          return (
            <li key={c.key}>
              <Card>
                <form action={saveCountry} className="flex flex-col gap-2">
                  <input type="hidden" name="country" value={c.key} />
                  <input type="hidden" name="brand_id" value={brand?.id ?? ''} />
                  <p className="font-medium">
                    {c.label} {c.currency && <span className="text-sm text-muted">({c.currency})</span>}
                  </p>
                  <div className="grid grid-cols-2 items-end gap-2 text-xs text-muted">
                    {c.key !== '*' ? (
                      <label className="flex flex-col gap-1">
                        {t('settings.hours')}
                        <input name="hours" inputMode="decimal" defaultValue={String(c.hours_per_week)} disabled={!canEdit} className={inp} />
                      </label>
                    ) : (
                      <span />
                    )}
                    <label className="flex flex-col gap-1">
                      {t('settings.min')}
                      <input name="min" inputMode="numeric" defaultValue={r ? String(r.monthly_pln_min) : ''} disabled={!canEdit} className={inp} />
                    </label>
                    <label className="flex flex-col gap-1">
                      {t('settings.target')}
                      <input name="target" inputMode="numeric" defaultValue={r ? String(r.monthly_pln_target) : ''} disabled={!canEdit} className={inp} />
                    </label>
                    <label className="flex flex-col gap-1">
                      {t('settings.max')}
                      <input name="max" inputMode="numeric" defaultValue={r?.monthly_pln_max != null ? String(r.monthly_pln_max) : ''} disabled={!canEdit} className={inp} />
                    </label>
                  </div>
                  {c.key !== '*' && (
                    <label className="flex flex-col gap-1 text-xs text-muted">
                      {t('settings.showcase')}
                      <input
                        name="showcase"
                        inputMode="numeric"
                        placeholder={t('settings.showcaseAuto')}
                        defaultValue={c.showcase_rank != null ? String(c.showcase_rank) : ''}
                        disabled={!canEdit}
                        className={inp}
                      />
                    </label>
                  )}
                  {c.key !== '*' && (
                    <label className="flex items-center justify-between gap-3 text-xs text-muted">
                      {t('settings.color')}
                      <input
                        type="color"
                        name="color"
                        defaultValue={c.color ?? '#475569'}
                        disabled={!canEdit}
                        className="h-11 w-16 cursor-pointer rounded-lg border border-border bg-bg p-1"
                      />
                    </label>
                  )}
                  {c.key !== '*' && (
                    <label className="flex items-center justify-between gap-3 text-xs text-muted">
                      {t('settings.isEurope')}
                      <input type="checkbox" name="is_europe" defaultChecked={c.is_europe !== false} disabled={!canEdit} className="h-6 w-6" />
                    </label>
                  )}
                  {c.hours_assumption_note && <p className="text-xs text-muted">{c.hours_assumption_note}</p>}
                  {canEdit && <button className="h-11 rounded-lg border border-border text-sm font-medium active:scale-[0.98]">{t('settings.save')}</button>}
                </form>
              </Card>
            </li>
          );
        })}
      </ul>
    </>
  );
}
