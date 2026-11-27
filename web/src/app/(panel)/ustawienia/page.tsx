import { Card, PageTitle } from '@/components/Card';
import { getSessionWithRole } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';
import { logout } from '../actions';

export default async function SettingsPage() {
  const { supabase, user, role } = await getSessionWithRole();
  const { data: countries } = await supabase
    .from('country_settings')
    .select('country, name_pl, flag, currency, hours_per_week, hours_assumption_note, is_enabled')
    .order('name_pl');

  return (
    <>
      <PageTitle>{t('settings.title')}</PageTitle>
      <Card className="mb-4">
        <p className="text-sm text-muted">{user?.email}</p>
        <p>{t('settings.role', { role: t(`role.${role}`) })}</p>
        <form action={logout} className="mt-3">
          <button className="h-12 w-full rounded-xl border border-border">{t('auth.logout')}</button>
        </form>
      </Card>
      <h2 className="mb-2 font-semibold">{t('settings.countries')}</h2>
      <ul className="flex flex-col gap-2">
        {(countries ?? []).map((c) => (
          <li key={c.country}>
            <Card>
              <div className="flex items-center justify-between">
                <span>
                  {c.flag} {c.name_pl} <span className="text-muted">({c.currency})</span>
                </span>
                <span className="font-medium">{t('settings.hoursPerWeek', { hours: c.hours_per_week })}</span>
              </div>
              {c.hours_assumption_note && <p className="mt-1 text-xs text-muted">{c.hours_assumption_note}</p>}
            </Card>
          </li>
        ))}
      </ul>
    </>
  );
}
