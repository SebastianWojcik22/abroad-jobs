import type { Metadata } from 'next';
import Script from 'next/script';
import { Analytics } from '@vercel/analytics/next';
import { DM_Mono, Urbanist } from 'next/font/google';

/*
  Strona publiczna na zestawie taste-skill (public/kit, licencja MIT w public/kit/LICENSE.txt).
  type: software · deal: hero photo (pełne zdjęcie, na prośbę właściciela), nav plain (z nav-mega bez panelu: 4 kotwice jednej strony),
  close close-type, footer footer-dark, rhythm space, buttons solid, mark initial, ground sage,
  paleta właściciela: biel + kobalt, kwoty na zielono (wybór właściciela z 3 propozycji, 11.12.2026), pismo urbanist (Urbanist + DM Mono), moment liquid-type (sekcja #zasada).
  Wysokości sekcji: na prośbę właściciela (telefon najpierw) sekcje mają wysokość treści, nie ekranu.
  Linki między stroną a panelem są zwykłymi <a> (pełne przeładowanie), żeby style zestawu nie
  przechodziły do panelu.
*/

const urbanist = Urbanist({ subsets: ['latin', 'latin-ext'], weight: ['400', '500', '600', '700'], display: 'swap' });
const dmMono = DM_Mono({ subsets: ['latin', 'latin-ext'], weight: ['400', '500'], display: 'swap' });

export const metadata: Metadata = {
  other: { 'page-type': 'software', 'site-kind': 'software' },
};

const KIT = ['system.css', 'ui/cards.css', 'motion/motion.css', 'backgrounds/backgrounds.css', 'layout/layout.css', 'layout/demo.css'];

const tokens = `:root{
--p-bg:#eef2f8;--p-surface:#e4eaf3;--p-ink:#0a1222;--p-muted:#3f4a5e;
--p-accent:#2346e8;--p-accent-ink:#ffffff;--p-action:#2346e8;--p-action-ink:#ffffff;
--p-inv-bg:#0d1526;--p-inv-surface:#16213a;--p-inv-ink:#f2f5fb;--p-inv-muted:#c3cbdb;
--p-inv-accent:#7c9bff;--p-inv-accent-ink:#0b1020;--p-inv-action:#7c9bff;--p-inv-action-ink:#0b1020;
--s-acc:#2346e8;--s-acc-ink:#ffffff;--s-acc-soft:#e3e9ff;--s-acc-deep:#1a35b8;--s-hi:#9db4ff;
--s-dark:#0d1526;--s-shade:#0a1020;--s-pay:#15803d;--s-eyebrow:#2346e8;--s-line:rgb(13 21 38/.16);
--font-display:${urbanist.style.fontFamily},system-ui,sans-serif;
--font-text:${urbanist.style.fontFamily},system-ui,sans-serif;
--font-mono:${dmMono.style.fontFamily},ui-monospace,Menlo,Consolas,monospace;
--display-weight:600;--display-tracking:-0.03em;--display-tracking-xl:-0.04em}`;

// atrybuty <html>, których wymaga zestaw; ustawiane przed pierwszym malowaniem
const boot = `(function(d){d.lang='pl';d.dataset.type='software';d.dataset.radius='soft';d.dataset.ground='sage';d.dataset.buttons='solid';d.dataset.motion='';d.classList.add('m-enter','mo-js');setTimeout(function(){d.classList.add('m-enter-done')},700);setTimeout(function(){d.classList.add('mo-safe')},2500)})(document.documentElement)`;

export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      {KIT.map((f) => (
        <link key={f} rel="stylesheet" href={`/kit/${f}`} precedence="kit" />
      ))}
      <style precedence="kit-page" href="site-tokens">
        {tokens}
      </style>
      {/* eslint-disable-next-line @next/next/no-css-tags -- style zestawu tylko dla strony publicznej */}
      <link rel="stylesheet" href="/site.css" precedence="kit-page" />
      <script dangerouslySetInnerHTML={{ __html: boot }} />
      {children}
      <Script type="module" src="/kit/system.js" strategy="afterInteractive" />
      <Script type="module" src="/kit/motion/motion.js" strategy="afterInteractive" />
      <Script type="module" src="/kit/layout/layout.js" strategy="afterInteractive" />
      {/* Vercel Web Analytics: anonimowe liczenie odwiedzin, bez cookies; tylko strona publiczna, nie panel */}
      <Analytics />
    </>
  );
}
