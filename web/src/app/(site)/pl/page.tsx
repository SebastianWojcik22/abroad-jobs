import type { Metadata } from 'next';
import { Icon, isIcon, type IconName } from '@/components/Icon';
import type { Teaser } from '@/components/site/TeaserCard';
import { teaserPay } from '@/components/site/pay';
import { DEFAULT_HOURS, getCountries, getFx, type CountrySetting } from '@/lib/jobs';
import { createClient } from '@/lib/supabase/server';
import { plural, t } from '@/lib/i18n';
import { BASIC_LEVELS, parseLevel } from '@/lib/filters';
import { AREAS, areaOf, parseArea, type Area } from '@/lib/area';
import { displayTitle } from '@/lib/title';
import { CountryTag, countryStyle } from '@/components/site/CountryTag';
import { PRICE_LABEL, siteUrl } from '@/lib/billing';
import {
  dailyBelow,
  fmtInt,
  getCategoryCounts,
  getCountryOrder,
  getAreaCounts,
  getSiteStats,
  priceNumber,
  type SiteStats,
} from '@/components/site/stats';

export const revalidate = 600; // strona sprzedażowa odświeżana co 10 min (filtr ?level renderuje dynamicznie)

function copyFor(s: SiteStats | null) {
  const offers = s && s.approved > 0 ? s.approved : 0;
  return { offers, offersWord: plural(offers, t('site.num.offers')) };
}

export async function generateMetadata(): Promise<Metadata> {
  const supabase = await createClient();
  const [s, countries] = await Promise.all([getSiteStats(supabase), getCountries(supabase)]);
  const names = (await getCountryOrder(supabase, countries))
    .slice(0, 3)
    .map((c) => countries[c].name_pl)
    .join(', ');
  const ok = s && s.approved >= 20 && names;
  const title = ok ? t('site.title', { n: fmtInt(s.approved) }) : t('site.titleFallback');
  const description = ok
    ? t('site.description', {
        n: fmtInt(s.approved),
        c: s.countries,
        names,
        acc: fmtInt(s.acc_included),
        noexp: fmtInt(s.no_experience),
      })
    : t('site.descriptionFallback');
  return {
    metadataBase: new URL(siteUrl()),
    title: { absolute: title },
    description,
    alternates: { canonical: '/pl', languages: { 'pl-PL': '/pl', 'x-default': '/pl' } },
    robots: { index: true, follow: true },
    openGraph: {
      title,
      description,
      type: 'website',
      locale: 'pl_PL',
      url: '/pl',
      siteName: t('site.brand'),
      images: ['/img/alps-1600.jpg'],
    },
    twitter: { card: 'summary_large_image', title, description },
  };
}

const BUY = '/kup';
const CARDS = 6;
const GAINS = ['employer', 'apply', 'pln', 'acc', 'noexp', 'daily'] as const;
const FAQ = [1, 7, 2, 3, 4, 5, 6] as const;
const CATS = 6;

const Arrow = () => (
  <svg className="m-arrow" viewBox="0 0 12 12" aria-hidden="true">
    <path className="m-arrow__stem" d="M1 6h8" />
    <path className="m-arrow__head" d="M4.5 2.5 8 6l-3.5 3.5" />
  </svg>
);

const fmtPln = (n: number) => `${(Math.round(n / 100) * 100).toLocaleString('pl-PL')} zł`;
const GAIN_ICON: Record<string, IconName> = {
  employer: 'building',
  apply: 'link',
  pln: 'wallet',
  acc: 'home',
  noexp: 'check',
  daily: 'bell',
};

export default async function Home({
  searchParams,
}: {
  searchParams: Promise<{ level?: string; obszar?: string }>;
}) {
  const sp = await searchParams;
  const level = parseLevel(sp.level);
  const area = parseArea(sp.obszar);
  const supabase = await createClient();
  const [{ data: teaserData }, s, fx, countries, cats, { data: proData }] = await Promise.all([
    supabase.rpc('public_teasers', { max_rows: 200 }),
    getSiteStats(supabase),
    getFx(supabase),
    getCountries(supabase),
    getCategoryCounts(supabase),
    supabase.rpc('public_pro_counts'),
  ]);
  const proTotal = ((proData as { offers: number | string }[] | null) ?? []).reduce(
    (n, r) => n + Number(r.offers || 0),
    0,
  );
  const areas = await getAreaCounts(supabase, countries);
  const teasers = ((teaserData as Teaser[] | null) ?? []).filter((j) => !area || areaOf(j.country, countries) === area);
  const homeHref = (p: { level?: string | null; obszar?: Area | null }) => {
    const q = new URLSearchParams();
    if (p.level) q.set('level', p.level);
    if (p.obszar) q.set('obszar', p.obszar);
    const qs = q.toString();
    return `/pl${qs ? `?${qs}` : ''}#oferty`;
  };
  const areaTabs = (dark: boolean) => (
    <div className={`s-tabs s-tabs--wrap s-areas${dark ? ' s-areas--dark' : ''}`} role="list" aria-label={t('site.area.label')}>
      {([null, ...AREAS] as (Area | null)[]).map((a) => {
        const n = a ? areas[a] : areas.eu + areas.swiat;
        const cls = `s-tab${area === a ? ' is-on' : ''}${!n ? ' is-zero' : ''}`;
        const body = (
          <>
            {t(`site.area.${a ?? 'all'}`)}
            <span>{n ? fmtInt(n) : t('site.area.soon')}</span>
          </>
        );
        return n ? (
          <a
            key={a ?? 'all'}
            role="listitem"
            href={homeHref({ level, obszar: a })}
            aria-current={area === a ? 'page' : undefined}
            className={cls}
          >
            {body}
          </a>
        ) : (
          <span key={a ?? 'all'} role="listitem" className={cls}>
            {body}
          </span>
        );
      })}
    </div>
  );
  const total = s?.approved ?? teasers.length;
  const { offers, offersWord } = copyFor(s);
  // liczby pokazujemy dopiero, gdy robią wrażenie; inaczej teksty bez liczb
  const big = s !== null && offers >= 20;
  const unlock = big
    ? t('site.unlockN', { n: fmtInt(offers), offers: plural(offers, t('site.stat.offers')) })
    : t('site.unlock');
  const hoursOf = (c: string) => countries[c]?.hours_per_week ?? DEFAULT_HOURS;
  const country = (c: string): Pick<CountrySetting, 'flag' | 'name_pl' | 'color'> =>
    countries[c] ?? { flag: '🌍', name_pl: c, color: null };

  const priced = teasers.map((j) => ({ j, pay: teaserPay(j, fx.rates, hoursOf(j.country)) }));
  const best = priced
    .filter((p) => p.pay.kind === 'offer' && p.pay.monthly)
    .sort((a, b) => b.pay.monthly! - a.pay.monthly!)[0];
  const counted = teasers.length < 200;
  const levelCount = (lv: string) => teasers.filter((j) => j.experience_level === lv).length;
  const shown = priced.filter(({ j }) => !level || j.experience_level === level).slice(0, CARDS);
  // ta sama liczba co na przycisku „Odblokuj N ofert” (wcześniej +1214 obok „Odblokuj 911”)
  const waiting = Math.max(0, (big ? offers : total) - shown.length);
  const inBase = await getCountryOrder(supabase, countries);
  const daily = dailyBelow();
  const ctaNote = daily
    ? t('site.ctaNote', { price: PRICE_LABEL, daily: t('site.daily', { n: daily }) })
    : t('site.ctaNoteShort', { price: PRICE_LABEL });
  const price = priceNumber();
  // najwyższa stawka w branży spośród najlepiej płatnych zajawek (tylko oferty z kwotą)
  const catPay = new Map<string, number>();
  for (const p of priced)
    if (p.pay.kind === 'offer' && p.pay.monthly && p.j.category)
      catPay.set(p.j.category, Math.max(catPay.get(p.j.category) ?? 0, p.pay.monthly));
  const catTiles = cats.filter((c) => c.category !== 'other' && c.offers > 0).slice(0, CATS);
  const h1 =
    best && best.pay.monthly! >= 5000
      ? t('site.h1Pay', { pay: fmtPln(Math.floor(best.pay.monthly! / 1000) * 1000) })
      : t('site.h1');
  const faqA = (n: number) =>
    n === 3
      ? s && s.no_experience >= 10
        ? t('site.faq.a3', { noexp: fmtInt(s.no_experience) })
        : t('site.faq.a3Fallback')
      : t(`site.faq.a${n}`);
  const bestHourly = best ? best.pay.monthly! / ((hoursOf(best.j.country) * 52) / 12) : 0;
  const leadNames = inBase.slice(0, 3).map((c) => countries[c].name_pl);
  const rest = (s?.countries ?? 0) - leadNames.length;
  const lead =
    big && leadNames.length === 3 && rest >= 2
      ? t('site.lead', { names: leadNames.join(', '), rest })
      : t('site.leadFallback');
  const nums: [number, string][] = s
    ? [
        [s.approved, 'offers'],
        [s.employers, 'employers'],
        [s.countries, 'countries'],
        [s.acc_included, 'acc'],
        [s.no_experience, 'noexp'],
        [s.new_week, 'week'],
      ]
    : [];
  const gainP = (g: string, n: number | undefined) => {
    const tpl = t(`site.gain.${g}.p`);
    if (!tpl.includes('{n}')) return tpl;
    return n && n >= 10 ? t(`site.gain.${g}.p`, { n: fmtInt(n) }) : t(`site.gain.${g}.pFallback`);
  };
  const gainN: Partial<Record<(typeof GAINS)[number], number>> = {
    acc: s?.acc_included,
    noexp: s?.no_experience,
    daily: s?.new_week,
  };
  const jsonLd = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'Organization',
        '@id': `${siteUrl()}/#org`,
        name: t('site.brand'),
        url: siteUrl(),
        logo: `${siteUrl()}/icon.png`,
      },
      {
        '@type': 'WebSite',
        '@id': `${siteUrl()}/#web`,
        name: t('site.brand'),
        url: siteUrl(),
        inLanguage: 'pl-PL',
        publisher: { '@id': `${siteUrl()}/#org` },
      },
      {
        '@type': 'FAQPage',
        mainEntity: FAQ.map((n) => ({
          '@type': 'Question',
          name: t(`site.faq.q${n}`),
          acceptedAnswer: { '@type': 'Answer', text: faqA(n) },
        })),
      },
    ],
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }}
      />
      <header className="nav site-nav">
        <div className="wrap nav__bar">
          <a className="skip-link" href="#top">
            {t('site.skip')}
          </a>
          <a className="nav__logo" href="#top">
            <span className="mark mark--initial" aria-hidden="true">
              G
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
              {s && s.new_week >= 10
                ? t('site.pillNew', { n: fmtInt(s.new_week) })
                : s && s.countries >= 3
                  ? t('site.pill', { n: s.countries, countries: plural(s.countries, t('site.stat.countries')) })
                  : t('site.pillDaily')}
            </p>
            <h1 id="hero-h">{h1}</h1>
            {big && areaTabs(true)}
            <p className="s-hero__lead">{lead}</p>
            {big && s && (
              <dl className="s-stats">
                <div className="s-stats__main">
                  <dd className="s-stats__sub">
                    {t('site.hero.split', { some: fmtInt(s.basic_some), pro: fmtInt(s.pro), total: fmtInt(offers) })}
                  </dd>
                  <dt>{plural(s.no_experience, t('site.hero.noexp'))}</dt>
                  <dd>{fmtInt(s.no_experience)}</dd>
                </div>
                <div>
                  <dt>{plural(s.employers, t('site.num.employers'))}</dt>
                  <dd>{fmtInt(s.employers)}</dd>
                </div>
                <div>
                  <dt>{plural(s.countries, t('site.num.countries'))}</dt>
                  <dd>{s.countries}</dd>
                </div>
              </dl>
            )}
            {best && (
              <p className="s-best">
                <span>{t('site.best')}</span>
                <b>{t('site.bestValue', { value: fmtPln(best.pay.monthly!) })}</b>
                <em>
                  {t('site.bestWhere', { title: displayTitle(best.j.title), country: country(best.j.country).name_pl })}
                </em>
                {price && bestHourly > price && <small>{t('site.bestHour')}</small>}
              </p>
            )}
            <a className="btn btn--primary s-cta" href={BUY}>
              {unlock}
              <Arrow />
            </a>
            <p className="s-hero__note">{ctaNote}</p>
            <p className="s-closed">
              <Icon name="lock" size={14} /> {t('site.closed')}
            </p>
          </div>
        </section>

        <section className="s-sec" id="oferty" aria-labelledby="oferty-h">
          <div className="wrap">
            <p className="s-eyebrow">{t('site.offers.eyebrow')}</p>
            <h2 id="oferty-h">{t('site.offers.h2')}</h2>
            <p className="s-sub">{t('site.offers.sub')}</p>
            {big && areaTabs(false)}
            {counted && teasers.length > 0 && (
              <div className="s-tabs s-tabs--wrap" role="list">
                {[null, ...BASIC_LEVELS]
                  .filter((lv) => !lv || levelCount(lv) > 0 || level === lv)
                  .map((lv) => (
                    <a
                      key={lv ?? 'all'}
                      role="listitem"
                      href={homeHref({ level: lv, obszar: area })}
                      aria-current={level === lv ? 'page' : undefined}
                      className={`s-tab${level === lv ? ' is-on' : ''}`}
                    >
                      {t(`level.${lv ?? 'all'}`)}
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
                    <a
                      key={j.id}
                      className="s-offer"
                      href={BUY}
                      aria-label={t('site.offerLabel', { title: displayTitle(j.title) })}
                    >
                      <span className="s-offer__top">
                        <CountryTag flag={c.flag} name={c.name_pl} color={c.color} />
                      </span>
                      <span className="s-offer__title">{displayTitle(j.title)}</span>
                      {pay.kind === 'min' && <span className="s-offer__note">{t('jobs.minWage.badge')}</span>}
                      <span className={`s-offer__pay s-offer__pay--${pay.kind}`}>
                        {pay.kind === 'none' ? t('jobs.noSalary') : pay.text.replace(/ brutto\/netto nieznane$/, '')}
                      </span>
                      {pay.kind === 'min' && <span className="s-offer__note">{pay.note}</span>}
                      <span className="s-offer__tags">
                        {j.experience_level === 'none' && <span>{t('level.none')}</span>}
                        {j.accommodation === 'included' && <span>{t('site.accIncluded')}</span>}
                        {j.category && j.category !== 'other' && (
                          <span className="s-tag">{t(`cat.${j.category}`)}</span>
                        )}
                      </span>
                      <span className="s-offer__lock">
                        <span className="s-offer__blur" aria-hidden="true">
                          <span>████████ ██████ GmbH</span>
                          <span>██████████, {c.name_pl}</span>
                        </span>
                        <span className="s-offer__key">
                          <Icon name="lock" size={16} /> {t('site.reveal')}
                        </span>
                      </span>
                    </a>
                  );
                })}
                {waiting > 0 && (
                  <a className="s-offer s-offer--more" href={BUY}>
                    <span className="s-offer__count">+{waiting.toLocaleString('pl-PL')}</span>
                    <span>{t('site.waiting', { more: plural(waiting, t('site.stat.more')) })}</span>
                    <span className="s-offer__key">{unlock}</span>
                  </a>
                )}
              </div>
            ) : (
              <p className="s-sub">{t('site.noOffers')}</p>
            )}
          </div>
        </section>

        {catTiles.length >= 3 && (
          <section className="s-sec s-sec--alt" id="branze" aria-labelledby="branze-h">
            <div className="wrap">
              <p className="s-eyebrow">{t('site.cats.eyebrow')}</p>
              <h2 id="branze-h">{t('site.cats.h2')}</h2>
              <p className="s-sub">{t('site.cats.sub')}</p>
              <div className="s-cats">
                {catTiles.map((c) => {
                  const label = t(`cat.${c.category}`);
                  const ico: IconName = isIcon(c.category) ? c.category : 'briefcase';
                  const pay = catPay.get(c.category);
                  return (
                    <a key={c.category} className="s-cat" href={BUY}>
                      <span className="s-cat__ico" aria-hidden="true">
                        <Icon name={ico} />
                      </span>
                      <span className="s-cat__name">{label}</span>
                      <span className="s-cat__n">
                        {fmtInt(c.offers)} {plural(c.offers, t('site.cats.offers'))}
                      </span>
                      {pay && pay >= 3000 && (
                        <span className="s-cat__pay">{t('site.cats.pay', { pay: fmtPln(pay) })}</span>
                      )}
                      {c.acc_included >= 5 && (
                        <span className="s-cat__tag">{t('site.cats.acc', { n: fmtInt(c.acc_included) })}</span>
                      )}
                      {c.no_experience >= 5 && (
                        <span className="s-cat__tag">{t('site.cats.noexp', { n: fmtInt(c.no_experience) })}</span>
                      )}
                    </a>
                  );
                })}
              </div>
              {proTotal >= 10 && (
                <p className="s-sub s-pro-note">
                  {t('site.pro.note', { n: fmtInt(proTotal) })} <a href={BUY}>{t('site.pro.cta')}</a>
                </p>
              )}
            </div>
          </section>
        )}

        <section className="s-sec" id="jak" aria-labelledby="jak-h">
          <div className="wrap">
            <p className="s-eyebrow">{t('site.how.eyebrow')}</p>
            <h2 id="jak-h">{t('site.how.h2')}</h2>
            <ol className="s-steps">
              {[1, 2, 3].map((n) => (
                <li key={n}>
                  <span className="s-steps__n" aria-hidden="true">
                    {n}
                  </span>
                  <span>
                    <b>{t(`site.how.${n}`)}</b>
                    {t(`site.how.${n}.p`, { price: PRICE_LABEL })}
                  </span>
                </li>
              ))}
            </ol>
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
            <p>{s && s.countries >= 3 ? t('site.band.p', { n: s.countries }) : t('site.band.pFallback')}</p>
            {inBase.length > 0 && (
              <ul className="s-flags">
                {inBase.map((c) => (
                  <li key={c} style={countryStyle(countries[c].color)}>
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
                    <Icon name={GAIN_ICON[g] ?? 'check'} />
                  </span>
                  <span>
                    <b>{t(`site.gain.${g}`)}</b>
                    {gainP(g, gainN[g])}
                  </span>
                </li>
              ))}
            </ul>
            <div className="s-guarantee">
              <span aria-hidden="true">
                <Icon name="shield" size={28} />
              </span>
              <span>
                <b>{t('site.guarantee')}</b>
                {t('site.guarantee.p', { price: PRICE_LABEL.split('/')[0] })}
              </span>
            </div>
            <a className="btn btn--primary s-cta" href={BUY}>
              {unlock}
              <Arrow />
            </a>
            <p className="s-hero__note s-note-dark">{ctaNote}</p>
          </div>
        </section>

        {big && (
          <section className="s-sec s-sec--alt" id="liczby" aria-labelledby="liczby-h">
            <div className="wrap">
              <p className="s-eyebrow">{t('site.nums.eyebrow')}</p>
              <h2 id="liczby-h">{t('site.nums.h2')}</h2>
              <ul className="s-nums">
                {AREAS.map((a) => (
                  <li key={a} className="s-nums__area">
                    <b>{areas[a] ? fmtInt(areas[a]) : t('site.area.soon')}</b>
                    <span>{t(`site.nums.area.${a}`)}</span>
                  </li>
                ))}
                {nums
                  .filter(([n]) => n > 0)
                  .map(([n, k]) => (
                    <li key={k}>
                      <b>{fmtInt(n)}</b>
                      <span>{t(`site.nums.${k}`)}</span>
                    </li>
                  ))}
              </ul>
              <a className="btn btn--primary s-cta" href={BUY}>
                {unlock}
                <Arrow />
              </a>
              <p className="s-hero__note s-note-dark">{t('site.nums.note')}</p>
            </div>
          </section>
        )}

        <section className="s-sec" id="pytania" aria-labelledby="pytania-h">
          <div className="wrap">
            <h2 id="pytania-h">{t('site.faq.title')}</h2>
            <div className="faq s-faq">
              {FAQ.map((n) => (
                <div className="faq__item" key={n}>
                  <h3>{t(`site.faq.q${n}`)}</h3>
                  <p>{faqA(n)}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="s-close" id="contact" aria-labelledby="close-h">
        <div className="wrap">
          <h2 id="close-h">{t('site.close.h2')}</h2>
          <p className="s-close__p">
            {big && s
              ? t('site.close.p', {
                  offers: `${fmtInt(offers)} ${offersWord}`,
                  employers: `${fmtInt(s.employers)} ${plural(s.employers, t('site.num.employers'))}`,
                  countries: `${s.countries} ${plural(s.countries, t('site.num.countries'))}`,
                  price: PRICE_LABEL,
                })
              : t('site.close.pFallback', { price: PRICE_LABEL })}
          </p>
          <a className="btn btn--primary s-cta" href={BUY}>
            {unlock}
            <Arrow />
          </a>
          <div className="s-foot">
            <a className="nav__logo" href="#top">
              <span className="mark mark--initial" aria-hidden="true">
                G
              </span>
              {t('site.brand')}
            </a>
            <nav aria-label={t('site.footer.page')}>
              <a href="#oferty">{t('site.nav.offers')}</a>
              <a href="#dostep">{t('site.nav.access')}</a>
              <a href="#pytania">{t('site.nav.faq')}</a>
              <a href="/login">{t('site.signIn')}</a>
            </nav>
            <p className="s-legal">
              © {new Date().getFullYear()} {t('site.brand')} · {t('site.footer.note')} ·{' '}
              <a href="/regulamin">{t('site.footer.terms')}</a> ·{' '}
              <a href="/polityka-prywatnosci">{t('site.footer.privacy')}</a>
            </p>
            <p className="s-legal">
              {t('site.credits')}{' '}
              <a href="https://commons.wikimedia.org/wiki/File:Sunrise_over_Lauterbrunnen_valley,_Switzerland.jpg">
                Vavaloin
              </a>
              ,{' '}
              <a href="https://commons.wikimedia.org/wiki/File:Fiordo_de_Geiranger_desde_Flydalsjuvet,_Noruega,_2019-09-07,_DD_59.jpg">
                Diego Delso
              </a>
              , Wikimedia Commons, <a href="https://creativecommons.org/licenses/by-sa/4.0">CC BY-SA 4.0</a>
            </p>
          </div>
        </div>
      </footer>

      <nav className="actionbar" aria-label={t('site.quick')}>
        <a className="btn btn--primary" href={BUY}>
          {t('site.unlockFor', { unlock, price: PRICE_LABEL })}
        </a>
      </nav>
    </>
  );
}
