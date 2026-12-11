import type { Metadata } from 'next';
import Script from 'next/script';
import { DM_Mono, Urbanist } from 'next/font/google';

/*
  Strona publiczna na zestawie taste-skill (public/kit, licencja MIT w public/kit/LICENSE.txt).
  type: software · deal: hero photo (pełne zdjęcie, na prośbę właściciela), nav plain (z nav-mega bez panelu: 4 kotwice jednej strony),
  close close-type, footer footer-dark, rhythm space, buttons solid, mark initial, ground sage,
  paleta właściciela: granat alpejski + złoto (zmiana na prośbę właściciela), pismo urbanist (Urbanist + DM Mono), moment liquid-type (sekcja #zasada).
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
--p-bg:#fbf8f3;--p-surface:#f3ede3;--p-ink:#0f1d2b;--p-muted:#56616d;
--p-accent:#f4b740;--p-accent-ink:#1d1405;--p-action:#f4b740;--p-action-ink:#1d1405;
--p-inv-bg:#0f1d2b;--p-inv-surface:#16283a;--p-inv-ink:#f7f3ec;--p-inv-muted:#a9b4bf;
--p-inv-accent:#f4b740;--p-inv-accent-ink:#1d1405;--p-inv-action:#f4b740;--p-inv-action-ink:#1d1405;
--s-acc:#f4b740;--s-acc-ink:#0f1d2b;--s-acc-soft:#fff3d6;--s-acc-deep:#7a4a06;--s-hi:#f4b740;
--s-dark:#0f1d2b;--s-shade:#0a1420;--s-pay:#a8640b;--s-eyebrow:#b7791f;--s-line:rgb(15 29 43/.1);
--font-display:${urbanist.style.fontFamily},system-ui,sans-serif;
--font-text:${urbanist.style.fontFamily},system-ui,sans-serif;
--font-mono:${dmMono.style.fontFamily},ui-monospace,Menlo,Consolas,monospace;
--display-weight:500;--display-tracking:-0.03em;--display-tracking-xl:-0.04em}`;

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
    </>
  );
}
