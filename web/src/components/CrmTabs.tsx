import Link from 'next/link';
import { t } from '@/lib/i18n';

const TABS = [
  { key: 'agencies', href: '/crm' },
  { key: 'employers', href: '/crm/pracodawcy' },
  { key: 'directory', href: '/crm/firmy' },
] as const;

export function CrmTabs({ active }: { active: (typeof TABS)[number]['key'] }) {
  return (
    <nav className="mb-3 grid grid-cols-3 gap-2 text-sm">
      {TABS.map((tab) =>
        tab.key === active ? (
          <span
            key={tab.key}
            className="flex h-11 items-center justify-center rounded-xl bg-accent px-1 text-center leading-tight font-semibold text-white dark:text-black"
          >
            {t(`crm.tab.${tab.key}`)}
          </span>
        ) : (
          <Link
            key={tab.key}
            href={tab.href}
            className="flex h-11 items-center justify-center rounded-xl border border-border bg-card px-1 text-center leading-tight"
          >
            {t(`crm.tab.${tab.key}`)}
          </Link>
        ),
      )}
    </nav>
  );
}
