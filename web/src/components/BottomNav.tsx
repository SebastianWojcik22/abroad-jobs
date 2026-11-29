'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { t } from '@/lib/i18n';

const ITEMS = [
  { href: '/oferty', key: 'nav.jobs', icon: '📋' },
  { href: '/tresci', key: 'nav.content', icon: '✍️' },
  { href: '/zrodla', key: 'nav.sources', icon: '🔌' },
  { href: '/crm', key: 'nav.crm', icon: '📞' },
  { href: '/ustawienia', key: 'nav.settings', icon: '⚙️' },
];

export function BottomNav() {
  const path = usePathname();
  return (
    <nav className="fixed inset-x-0 bottom-0 z-10 border-t border-border bg-card/95 pb-[env(safe-area-inset-bottom)] backdrop-blur">
      <ul className="mx-auto grid max-w-2xl grid-cols-5">
        {ITEMS.map((item) => {
          const active = path.startsWith(item.href);
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                aria-current={active ? 'page' : undefined}
                className={`flex h-16 flex-col items-center justify-center gap-0.5 text-xs ${
                  active ? 'font-semibold text-accent' : 'text-muted'
                }`}
              >
                <span aria-hidden className="text-xl leading-none">
                  {item.icon}
                </span>
                {t(item.key)}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
