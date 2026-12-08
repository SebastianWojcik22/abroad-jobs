import type { Metadata } from 'next';
import type { Teaser } from '@/components/site/TeaserCard';
import { teaserPay } from '@/components/site/pay';
import { DEFAULT_HOURS, getCountries, getFx, type CountrySetting } from '@/lib/jobs';
import { createClient } from '@/lib/supabase/server';
import { plural, t } from '@/lib/i18n';
import { LEVELS, parseLevel } from '@/lib/filters';
import { PRICE_LABEL } from '@/lib/billing';

export const revalidate = 600; // strona sprzedażowa odświeżana co 10 min (filtr ?level renderuje dynamicznie)

export const metadata: Metadata = {
  title: t('site.title'),
  description: t('site.description'),
  robots: { index: true, follow: true },
  openGraph: { title: t('site.title'), description: t('site.description'), type: 'website', images: ['/img/alps-1600.jpg'] },
  twitter: { card: 'summary_large_image' },
};

const BUY = '/kup';
const CARDS = 6;
const GAINS = ['employer', 'apply', 'pln', 'acc', 'noexp', 'daily'] as const;

const Arrow = () => (
  <svg className="m-arrow" viewBox="0 0 12 12" aria-hidden="true">
    <path className="m-arrow__stem" d="M1 6h8" />
    <path className="m-arrow__head" d="M4.5 2.5 8 6l-3.5 3.5" />
  </svg>
);

const fmtPln = (n: number) => `${(Math.round(n / 100) * 100).toLocaleString('pl-PL')} zł`;
const noEmoji = (s: string) => s.replace(/^\S+ /, '');

export default async function Home({ searchParams }: { searchParams: Promise<{ level?: string }> }) {
  const level = parseLevel((await searchParams).level);
  const supabase = await createClient();
  const [{ data: teaserData }, { data: stats }, fx, countries] = await Promise.all([
    supabase.rpc('public_teasers', { max_rows: 200 }),
    supabase.rpc('public_stats'),
    getFx(supabase),
    getCountries(supabase),
  ]);
  const teasers = (teaserData as Teaser[] | null) ?? [];
  const s = (stats as { approved: number; countries: number; with_salary: number }[] | null)?.[0];
  const total = s?.approved ?? teasers.length;
  const hoursOf = (c: string) => countries[c]?.hours_per_week ?? DEFAULT_HOURS;
  const country = (c: string): Pick<CountrySetting, 'flag' | 'name_pl'> => countries[c] ?? { flag: '🌍', name_pl: c };

  const priced = teasers.map((j) => ({ j, pay: teaserPay(j, fx.rates, hoursOf(j.country)) }));
  const best = priced.filter((p) => p.pay.kind === 'offer' && p.pay.monthly).sort((a, b) => b.pay.monthly! - a.pay.monthly!)[0];
  const counted = teasers.length < 200;
  const levelCount = (lv: string) => teasers.filter((j) => j.experience_level === lv).length;
  const shown = priced.filter(({ j }) => !level || j.experience_level === level).slice(0, CARDS);
  const waiting = Math.max(0, total - shown.length);
  const inBase = [...new Set(teasers.map((j) => j.country))].filter((c) => countries[c]);

  return (
    <>
      <header className="nav site-nav">
        <div className="wrap nav__bar">
          <a className="skip-link" href="#top">
            {t('site.skip')}
          </a>
          <a className="nav__logo" href="#top">
            <span className="mark mark--initial" aria-hidden="true">
              P
            </span>
            {t('site.brand')}
          </a>
          <nav className="nav__links" aria-label={t('site.navLabel')}>
            <div className="nav__item">
              <a className="nav__link" href="#oferty">
                {t('site.nav.offers')}
              </a>
            </div>
            <div className="nav__item">
              <a className="nav__link" href="#dostep">
                {t('site.nav.access')}
              </a>
            </div>
            <div className="nav__item">
              <a className="nav__link" href="#pytania">
                {t('site.nav.faq')}
              </a>
            </div>
          </nav>
          <div className="nav__actions">
            <a className="nav__link" href="/login">
              {t('site.signIn')}
            </a>
            <a className="btn btn--primary" href={BUY}>
              {t('site.buy')}
            </a>
          </div>
          <button className="nav__toggle" type="button" aria-expanded="false" aria-label={t('site.menu')}>
            <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
              <path d="M2 5h14M2 13h14" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
            </svg>
          </button>
        </div>
      </header>

      <main id="top">
        <section className="s-hero" data-enter aria-labelledby="hero-h">
          <picture className="s-hero__bg">
            <source media="(max-width: 639px)" srcSet="/img/alps-phone.jpg 780w" sizes="100vw" />
            <img
              src="/img/alps-1600.jpg"
              srcSet="/img/alps-960.jpg 960w, /img/alps-1600.jpg 1600w"
              sizes="100vw"
              width={1600}
              height={1067}
              alt={t('site.heroAlt')}
              fetchPriority="high"
              decoding="async"
            />
          </picture>
          <div className="wrap s-hero__inner">
            <p className="s-pill">
              <span className="s-dot" aria-hidden="true" />
              {s && s.countries >= 3
                ? t('site.pill', { n: s.countries, countries: plural(s.countries, t('site.stat.countries')) })
                : t('site.pillDaily')}
            </p>
            <h1 id="hero-h">{t('site.h1')}</h1>
            <p className="s-hero__lead">{t('site.lead')}</p>
            {best && (
              <p className="s-best">
                <span>{t('site.best')}</span>
                <b>{t('site.bestValue', { value: fmtPln(best.pay.monthly!) })}</b>
              </p>
            )}
            <a className="btn btn--primary s-cta" href={BUY}>
              {t('site.unlock')}
              <Arrow />
            </a>
            <p className="s-hero__note">{t('site.ctaNote', { price: PRICE_LABEL })}</p>
          </div>
        </section>

        <section className="s-sec" id="oferty" aria-labelledby="oferty-h">
          <div className="wrap">
            <p className="s-eyebrow">{t('site.offers.eyebrow')}</p>
            <h2 id="oferty-h">{t('site.offers.h2')}</h2>
            <p className="s-sub">{t('site.offers.sub')}</p>
            {counted && teasers.length > 0 && (
              <div className="s-tabs" role="list">
                {[null, ...LEVELS]
                  .filter((lv) => !lv || levelCount(lv) > 0 || level === lv)
                  .map((lv) => (
                    <a
                      key={lv ?? 'all'}
                      role="listitem"
                      href={lv ? `/?level=${lv}#oferty` : '/#oferty'}
                      aria-current={level === lv ? 'page' : undefined}
                      className={`s-tab${level === lv ? ' is-on' : ''}`}
                    >
                      {noEmoji(t(`level.${lv ?? 'all'}`))}
                      <span>{lv ? levelCount(lv) : teasers.length}</span>
                    </a>
                  ))}
              </div>
            )}
            {shown.length ? (
              <div className="s-offers">
                {shown.map(({ j, pay }) => {
                  const c = country(j.country);
                  return (
                    <a key={j.id} className="s-offer" href={BUY} aria-label={t('site.offerLabel', { title: j.title })}>
                      <span className="s-offer__top">
                        <span className="s-offer__flag" aria-hidden="true">
                          {c.flag}
                        </span>
                        {c.name_pl}
                        {j.category && j.category !== 'other' && <span className="s-muted"> · {noEmoji(t(`cat.${j.category}`))}</span>}
                      </span>
                      <span className="s-offer__title">{j.title}</span>
                      <span className={`s-offer__pay s-offer__pay--${pay.kind}`}>
                        {pay.kind === 'none' ? t('jobs.noSalary') : pay.text.replace(/ brutto\/netto nieznane$/, '')}
                      </span>
                      {pay.kind === 'min' && <span className="s-offer__note">{t('jobs.minWage.note')}</span>}
                      {(j.experience_level === 'none' || j.accommodation === 'included') && (
                        <span className="s-offer__tags">
                          {j.experience_level === 'none' && <span>{noEmoji(t('level.none'))}</span>}
                          {j.accommodation === 'included' && <span>{t('site.accIncluded')}</span>}
                        </span>
                      )}
                      <span className="s-offer__lock">
                        <span className="s-offer__blur" aria-hidden="true">
                          <span>████████ ██████ GmbH</span>
                          <span>██████████, {c.name_pl}</span>
                        </span>
                        <span className="s-offer__key">🔒 {t('site.reveal')}</span>
                      </span>
                    </a>
                  );
                })}
                {waiting > 0 && (
                  <a className="s-offer s-offer--more" href={BUY}>
                    <span className="s-offer__count">+{waiting.toLocaleString('pl-PL')}</span>
                    <span>{t('site.waiting', { more: plural(waiting, t('site.stat.more')) })}</span>
                    <span className="s-offer__key">🔓 {t('site.unlock')}</span>
                  </a>
                )}
              </div>
            ) : (
              <p className="s-sub">{t('site.noOffers')}</p>
            )}
          </div>
        </section>

        <section className="s-band" aria-labelledby="kraje-h">
          <picture className="s-band__bg">
            <source media="(max-width: 639px)" srcSet="/img/fjord-phone.jpg 780w" sizes="100vw" />
            <img
              src="/img/fjord-1440.jpg"
              srcSet="/img/fjord-800.jpg 800w, /img/fjord-1440.jpg 1440w"
              sizes="100vw"
              width={1440}
              height={962}
              alt={t('site.bandAlt')}
              loading="lazy"
              decoding="async"
            />
          </picture>
          <div className="wrap s-band__inner">
            <h2 id="kraje-h">{t('site.band.h2')}</h2>
            <p>{t('site.band.p')}</p>
            {inBase.length > 0 && (
              <ul className="s-flags">
                {inBase.map((c) => (
                  <li key={c}>
                    <span aria-hidden="true">{countries[c].flag}</span> {countries[c].name_pl}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        <section className="s-sec" id="dostep" aria-labelledby="dostep-h">
          <div className="wrap">
            <p className="s-eyebrow">{t('site.gain.eyebrow')}</p>
            <h2 id="dostep-h">{t('site.gain.h2', { price: PRICE_LABEL })}</h2>
            <ul className="s-gains">
              {GAINS.map((g) => (
                <li key={g}>
                  <span className="s-gains__ico" aria-hidden="true">
                    {t(`site.gain.${g}.ico`)}
                  </span>
                  <span>
                    <b>{t(`site.gain.${g}`)}</b>
                    {t(`site.gain.${g}.p`)}
                  </span>
                </li>
              ))}
            </ul>
            <a className="btn btn--primary s-cta" href={BUY}>
              {t('site.unlock')}
              <Arrow />
            </a>
            <p className="s-hero__note s-note-dark">{t('site.ctaNote', { price: PRICE_LABEL })}</p>
          </div>
        </section>

        <section className="s-sec s-sec--alt" id="zrodla" aria-labelledby="zrodla-h">
          <div className="wrap">
            <p className="s-eyebrow">{t('site.trust.eyebrow')}</p>
            <h2 id="zrodla-h">{t('site.trust.h2')}</h2>
            <div className="s-trust">
              {[1, 2, 3].map((n) => (
                <div key={n} className="s-trust__item">
                  <span className="s-gains__ico" aria-hidden="true">
                    {t(`site.trust.${n}.ico`)}
                  </span>
                  <h3>{t(`site.trust.${n}`)}</h3>
                  <p>{t(`site.trust.${n}.p`)}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="s-sec" id="pytania" aria-labelledby="pytania-h">
          <div className="wrap">
            <h2 id="pytania-h">{t('site.faq.title')}</h2>
            <div className="faq s-faq">
              {[1, 2, 3, 4].map((n) => (
                <div className="faq__item" key={n}>
                  <h3>{t(`site.faq.q${n}`)}</h3>
                  <p>{t(`site.faq.a${n}`)}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="s-close" id="contact" aria-labelledby="close-h">
        <div className="wrap">
          <h2 id="close-h">{t('site.close.h2')}</h2>
          <p className="s-close__p">{t('site.close.p', { price: PRICE_LABEL })}</p>
          <a className="btn btn--primary s-cta" href={BUY}>
            {t('site.unlock')}
            <Arrow />
          </a>
          <div className="s-foot">
            <a className="nav__logo" href="#top">
              <span className="mark mark--initial" aria-hidden="true">
                P
              </span>
              {t('site.brand')}
            </a>
            <nav aria-label={t('site.footer.page')}>
              <a href="#oferty">{t('site.nav.offers')}</a>
              <a href="#dostep">{t('site.nav.access')}</a>
              <a href="#pytania">{t('site.nav.faq')}</a>
              <a href="/login">{t('site.signIn')}</a>
              <a href="/regulamin">{t('site.footer.terms')}</a>
            </nav>
            <p className="s-legal">
              © {new Date().getFullYear()} {t('site.brand')} · {t('site.footer.note')}
            </p>
            <p className="s-legal">
              {t('site.credits')}{' '}
              <a href="https://commons.wikimedia.org/wiki/File:Sunrise_over_Lauterbrunnen_valley,_Switzerland.jpg">Vavaloin</a>,{' '}
              <a href="https://commons.wikimedia.org/wiki/File:Fiordo_de_Geiranger_desde_Flydalsjuvet,_Noruega,_2019-09-07,_DD_59.jpg">
                Diego Delso
              </a>
              , Wikimedia Commons,{' '}
              <a href="https://creativecommons.org/licenses/by-sa/4.0">CC BY-SA 4.0</a>
            </p>
          </div>
        </div>
      </footer>

      <nav className="actionbar" aria-label={t('site.quick')}>
        <a className="btn btn--primary" href={BUY}>
          {t('site.unlock')} · {PRICE_LABEL}
        </a>
      </nav>
    </>
  );
}
