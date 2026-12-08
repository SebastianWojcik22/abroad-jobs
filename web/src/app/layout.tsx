import type { Metadata, Viewport } from 'next';
import './globals.css';
import { t } from '@/lib/i18n';
import { RegisterSW } from '@/components/RegisterSW';

export const metadata: Metadata = {
  title: t('app.name'),
  applicationName: t('app.short'),
  appleWebApp: { capable: true, title: t('app.short'), statusBarStyle: 'default' },
  robots: { index: false, follow: false },
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#f6f7f9' },
    { media: '(prefers-color-scheme: dark)', color: '#0b0f14' },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pl" suppressHydrationWarning>
      <body className="min-h-dvh antialiased">
        {children}
        <RegisterSW />
      </body>
    </html>
  );
}
