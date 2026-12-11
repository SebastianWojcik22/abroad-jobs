import { redirect } from 'next/navigation';
import { BottomNav } from '@/components/BottomNav';
import { Card } from '@/components/Card';
import { getSessionWithRole } from '@/lib/supabase/server';
import { t } from '@/lib/i18n';
import { logout } from './actions';

export const dynamic = 'force-dynamic';

export default async function PanelLayout({ children }: { children: React.ReactNode }) {
  const { user, role } = await getSessionWithRole();
  if (!user) redirect('/login');

  if (!role) {
    return (
      <main className="mx-auto max-w-md px-4 pt-16">
        <Card>
          <h1 className="mb-2 text-xl font-semibold">{t('auth.noAccess.title')}</h1>
          <p className="mb-4 text-muted">{t('auth.noAccess.body', { email: user.email ?? '' })}</p>
          <form action={logout}>
            <button className="h-12 w-full rounded-xl border border-border">{t('auth.logout')}</button>
          </form>
        </Card>
      </main>
    );
  }

  return (
    <>
      <main className="mx-auto max-w-2xl px-4 pt-[max(1rem,env(safe-area-inset-top))] pb-28">
        <a
          href="/premium"
          className="mb-4 flex min-h-12 items-center justify-between gap-3 rounded-xl bg-accent/10 px-4 text-sm"
        >
          <span>
            <strong className="block">{t('panel.clientView')}</strong>
            <span className="text-muted">{t('panel.clientViewSub')}</span>
          </span>
          <span aria-hidden>↗</span>
        </a>
        {children}
      </main>
      <BottomNav />
    </>
  );
}
