import type { Metadata } from "next";
import { stripEmoji } from "@/lib/description";
import { Icon } from "@/components/Icon";
import { cityLabel, cleanTitle, displayEmployer } from "@/lib/title";
import { CountryTag, countryStyle } from "@/components/site/CountryTag";
import { LoginHelp } from "@/components/LoginHelp";
import { HARD } from "@/components/Requirements";
import { accommodationValue } from "@/components/AccommodationLine";
import { teaserPay } from "@/components/site/pay";
import type { Teaser } from "@/components/site/TeaserCard";
import {
  IT_SUBS,
  BASIC_LEVELS,
  PRO_CATS,
  subKey,
  parseCat,
  parseItSub,
  parseLevel,
  parseProCat,
  parseSegment,
  parseSort,
  sortOffers,
  parsePay,
  needsLanguage,
} from "@/lib/filters";
import { salaryView } from "@/lib/salary";
import { AREAS, areaOf, parseArea, type Area } from "@/lib/area";
import {
  benefitsText,
  contractText,
  deadlineText,
  scheduleText,
  startText,
  type JobFacts,
} from "@/lib/facts";
import {
  DEFAULT_HOURS,
  getCountries,
  getFx,
  getMinWages,
  getRefs,
  minWageFor,
  localContent,
  plTitle,
  sectorMinWage,
  type CountrySetting,
} from "@/lib/jobs";
import { minWageView } from "@/components/SalaryLine";
import { fetchAll } from "@/lib/fetchAll";
import { createClient } from "@/lib/supabase/server";
import { plural, t } from "@/lib/i18n";
import { openBillingPortal } from "../kup/actions";
import { PayFilter } from "@/components/site/PayFilter";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: { absolute: "Twoje oferty | GetBetterJob" },
  robots: { index: false, follow: false },
};

const PAGE = 40;

type SP = {
  sekcja?: string;
  spec?: string;
  sort?: string;
  zestawka?: string;
  kraj?: string;
  obszar?: string;
  poziom?: string;
  branza?: string;
  zakw?: string;
  bezwym?: string;
  bezjez?: string;
  placa?: string;
  ile?: string;
  welcome?: string;
};

function Head({ manage }: { manage: boolean }) {
  return (
    <header className="s-ph">
      <div className="wrap s-ph__bar">
        <a className="s-ph__logo" href="/pl">
          <span className="mark mark--initial" aria-hidden="true">
            G
          </span>
          {t("site.brand")}
        </a>
        {manage && (
          <form action={openBillingPortal}>
            <button className="s-ph__manage">{t("premium.manage")}</button>
          </form>
        )}
      </div>
    </header>
  );
}

function Gate({ children }: { children: React.ReactNode }) {
  return (
    <>
      <Head manage={false} />
      <main className="wrap s-gate">{children}</main>
    </>
  );
}

/** Filtr-lista rozwijana: „Kraj: Holandia ⌄”, po otwarciu przyciski z liczbą ofert. */
function Drop({
  label,
  value,
  active,
  children,
}: {
  label: string;
  value: React.ReactNode;
  active: boolean;
  children: React.ReactNode;
}) {
  return (
    <details className={`s-drop${active ? " is-on" : ""}`}>
      <summary>
        <span className="s-drop__k">{label}</span>
        <span className="s-drop__v">{value}</span>
        <Icon name="chevron" size={18} className="s-drop__ico" />
      </summary>
      <div className="s-drop__list" role="list" aria-label={label}>
        {children}
      </div>
    </details>
  );
}

/** Przełącznik filtra (link do adresu z filtrem albo bez niego). */
function Check({
  on,
  href,
  children,
}: {
  on: boolean;
  href: string;
  children: React.ReactNode;
}) {
  return (
    <a
      href={href}
      aria-current={on ? "true" : undefined}
      className={`s-check${on ? " is-on" : ""}`}
    >
      <span className="s-check__box" aria-hidden="true">
        {on && <Icon name="tick" size={14} />}
      </span>
      {children}
    </a>
  );
}

const hostOf = (url: string | null) => {
  try {
    return url ? new URL(url).hostname.replace(/^www\./, "") : null;
  } catch {
    return null;
  }
};

export default async function PremiumPage({
  searchParams,
}: {
  searchParams: Promise<SP>;
}) {
  const sp = await searchParams;
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    return (
      <Gate>
        <h1>{t("premium.gateTitle")}</h1>
        <p className="s-sub">{t("premium.loggedOut")}</p>
        <a href="/login?next=/premium" className="btn btn--primary s-cta">
          {t("login.title")}
        </a>
        <a href="/kup" className="s-gate__alt">
          {t("site.ctaShort")}
        </a>
        <LoginHelp />
      </Gate>
    );
  }

  const [{ data: isSub }, fx, countries, minWages] = await Promise.all([
    supabase.rpc("is_subscriber"),
    getFx(supabase),
    getCountries(supabase),
    getMinWages(supabase),
  ]);

  if (!isSub) {
    return (
      <Gate>
        <h1>{t("premium.paywall")}</h1>
        <a href="/kup" className="btn btn--primary s-cta">
          {t("site.ctaShort")}
        </a>
        <p className="s-sub">
          {t("premium.otherEmail", { email: user.email ?? "" })}{" "}
          <a href="/login?next=/premium">{t("premium.otherEmailCta")}</a>
        </p>
        <LoginHelp />
      </Gate>
    );
  }

  // 1) lekka lista wszystkich zaakceptowanych – liczniki filtrów i kolejność
  // baza oddaje najwyżej 1000 wierszy na zapytanie – pobieramy paczkami (inaczej oferty ponad 1000 znikają)
  const light = await fetchAll((from, to) =>
    supabase
      .from("jobs")
      .select(
        "id, country, region, occupation, experience_level, category, accommodation, requirements, languages_required, segment, subcategory, salary_min, salary_max, salary_currency, salary_period, salary_type, published_at",
      )
      .eq("review_status", "approved")
      .order("pay_score", { ascending: false, nullsFirst: false })
      .order("id")
      .range(from, to),
  );
  const seg = parseSegment(sp.sekcja);
  const pro = seg === "pro";
  const segCount = (s: string) =>
    (light ?? []).filter((j) => j.segment === s).length;
  const level = pro ? null : parseLevel(sp.poziom);
  const cat = pro ? parseProCat(sp.branza) : parseCat(sp.branza);
  const spec = pro && cat === "it" ? parseItSub(sp.spec) : null;
  const sort = parseSort(sp.sort);
  const withSalary = pro && sp.zestawka === "1";
  const monthly = (j: NonNullable<typeof light>[number]) =>
    salaryView(
      {
        min: j.salary_min != null ? Number(j.salary_min) : null,
        max: j.salary_max != null ? Number(j.salary_max) : null,
        currency: j.salary_currency,
        period: j.salary_period,
        type: j.salary_type,
      },
      fx.rates,
      countries[j.country]?.hours_per_week ?? DEFAULT_HOURS,
    )?.monthlyMin ?? null;
  // oferta bez stawki: minimum branżowe pokazane na karcie (do filtra „płaca od”)
  const floorPay = (j: NonNullable<typeof light>[number]) => {
    const mw = minWageFor(minWages, j);
    return mw
      ? (minWageView(mw, fx.rates, countries[j.country]?.hours_per_week ?? DEFAULT_HOURS)?.monthlyMin ?? null)
      : null;
  };
  const placa = parsePay(sp.placa);
  // kolejność: wg kwoty w zł widocznej na karcie albo wg daty (filters.sortOffers)
  const all = sortOffers(
    (light ?? [])
      .filter((j) => j.segment === seg)
      .map((j) => ({ ...j, monthly: monthly(j), floor: floorPay(j) })),
    sort,
  );
  const kraj = sp.kraj && countries[sp.kraj] ? sp.kraj : null;
  const area = parseArea(sp.obszar);
  const zakw = sp.zakw === "1";
  const bezwym = sp.bezwym === "1";
  const bezjez = sp.bezjez === "1";
  const isHardFree = (r: string[] | null) =>
    !(r ?? []).some((x) => HARD.test(x));
  const match = (
    j: (typeof all)[number],
    skip?: "kraj" | "poziom" | "branza" | "placa" | "obszar",
  ) =>
    (skip === "obszar" || !area || areaOf(j.country, countries) === area) &&
    (skip === "kraj" || !kraj || j.country === kraj) &&
    (skip === "poziom" || !level || j.experience_level === level) &&
    (skip === "branza" || !cat || j.category === cat) &&
    (!spec || j.subcategory === spec) &&
    (!withSalary || j.salary_min != null) &&
    (skip === "placa" || !placa || (j.monthly ?? j.floor ?? 0) >= placa) &&
    (!zakw || j.accommodation === "included") &&
    (!bezwym || isHardFree(j.requirements)) &&
    (!bezjez || !needsLanguage(j.languages_required, j.requirements));
  const hits = all.filter((j) => match(j));
  const limit = Math.min(Math.max(Number(sp.ile) || PAGE, PAGE), 400);
  const pageIds = hits.slice(0, limit).map((j) => j.id);

  // 2) pełne dane tylko dla pokazywanej strony
  const { data: full } = pageIds.length
    ? await supabase
        .from("jobs")
        .select(
          "id, title, employer_name, country, city, region, occupation, accommodation, accommodation_cost, accommodation_currency, accommodation_cost_period, salary_min, salary_max, salary_currency, salary_period, salary_type, apply_url, job_url, category, subcategory, experience_level, requirements, facts, application_deadline, segment, title_tr, content_tr",
        )
        .in("id", pageIds)
    : { data: [] };
  const byId = new Map((full ?? []).map((j) => [j.id, j]));
  const refs = await getRefs(supabase, pageIds);
  const jobs = pageIds
    .map((id) => byId.get(id))
    .filter((j): j is NonNullable<typeof j> => Boolean(j));

  const country = (
    c: string,
  ): Pick<CountrySetting, "flag" | "name_pl" | "color"> =>
    countries[c] ?? { flag: "🌍", name_pl: c, color: null };
  const count = (key: "kraj" | "poziom" | "branza", val: string) =>
    all.filter(
      (j) =>
        match(j, key) &&
        (key === "kraj"
          ? j.country
          : key === "poziom"
            ? j.experience_level
            : j.category) === val,
    ).length;
  const tally = (key: "country" | "category") => {
    const m = new Map<string, number>();
    for (const j of all) if (j[key]) m.set(j[key]!, (m.get(j[key]!) ?? 0) + 1);
    return [...m.entries()].sort((a, b) => b[1] - a[1]).map(([k]) => k);
  };
  const cur: Record<string, string | undefined> = {
    sekcja: pro ? "pro" : undefined,
    spec: spec ?? undefined,
    sort: sort === "pay" ? undefined : sort,
    zestawka: withSalary ? "1" : undefined,
    kraj: kraj ?? undefined,
    obszar: area ?? undefined,
    poziom: level ?? undefined,
    branza: cat ?? undefined,
    zakw: zakw ? "1" : undefined,
    bezwym: bezwym ? "1" : undefined,
    bezjez: bezjez ? "1" : undefined,
    placa: placa ? String(placa) : undefined,
  };
  const payLabel = (v: number) =>
    t("premium.f.payFrom", { v: v.toLocaleString("pl-PL") });
  const href = (patch: Record<string, string | undefined>) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries({ ...cur, ...patch }))
      if (v) q.set(k, v);
    const s = q.toString();
    return `/premium${s ? `?${s}` : ""}#oferty`;
  };
  const anyFilter = Object.entries(cur).some(([k, v]) => k !== "sekcja" && v);
  const clearHref = pro ? "/premium?sekcja=pro#oferty" : "/premium#oferty";
  const specCount = (sub: string) =>
    all.filter(
      (j) => match(j, "branza") && j.category === "it" && j.subcategory === sub,
    ).length;

  const catLabel = (c: string) => stripEmoji(t(`cat.${c}`));
  const countryList = tally("country").filter(
    (c) => !area || areaOf(c, countries) === area,
  );
  const areaCount = (a: Area | null) =>
    all.filter(
      (j) => match(j, "obszar") && (!a || areaOf(j.country, countries) === a),
    ).length;
  const catList = pro
    ? PRO_CATS.filter((c) => tally("category").includes(c))
    : tally("category").filter((c) => c !== "other");
  const specList = IT_SUBS.filter((s) => specCount(s) > 0);
  const n = hits.length;

  return (
    <>
      <Head manage />
      <main className="s-prem">
        <div className="wrap">
          {sp.welcome && (
            <p className="s-welcome" role="status">
              <b>{t("premium.welcomeTitle")}</b> {t("premium.welcomeText")}
            </p>
          )}
          <h1>{t("premium.title")}</h1>
          <div
            className="s-tabs s-segs"
            role="list"
            aria-label={t("premium.seg.label")}
          >
            {(["basic", "pro"] as const).map((s) => (
              <a
                key={s}
                role="listitem"
                href={
                  s === "pro" ? "/premium?sekcja=pro#oferty" : "/premium#oferty"
                }
                aria-current={seg === s ? "page" : undefined}
                className={`s-tab s-seg${seg === s ? " is-on" : ""}`}
              >
                {t(`premium.seg.${s}`)}
                <span>{segCount(s).toLocaleString("pl-PL")}</span>
              </a>
            ))}
          </div>
          <p className="s-sub">
            {pro ? t("premium.subPro") : t("premium.sub")}
          </p>

          <section
            className="s-filters"
            id="oferty"
            aria-label={t("premium.f.label")}
          >
            <div
              className="s-tabs"
              role="list"
              aria-label={t("site.area.label")}
            >
              {([null, ...AREAS] as (Area | null)[]).map((a) => {
                const n = areaCount(a);
                return (
                  <a
                    key={a ?? "all"}
                    role="listitem"
                    href={href({ obszar: a ?? undefined, kraj: undefined })}
                    aria-current={area === a ? "true" : undefined}
                    className={`s-tab${area === a ? " is-on" : ""}${!n ? " is-zero" : ""}`}
                  >
                    {stripEmoji(t(`site.area.${a ?? "all"}`))}
                    <span>{n ? n : t("site.area.soon")}</span>
                  </a>
                );
              })}
            </div>
            {!pro && (
              <div
                className="s-tabs"
                role="list"
                aria-label={t("premium.f.level")}
              >
                {[null, ...BASIC_LEVELS].map((lv) => (
                  <a
                    key={lv ?? "all"}
                    role="listitem"
                    href={href({ poziom: lv ?? undefined })}
                    aria-current={level === lv ? "true" : undefined}
                    className={`s-tab${level === lv ? " is-on" : ""}${lv && !count("poziom", lv) ? " is-zero" : ""}`}
                  >
                    {stripEmoji(t(`level.${lv ?? "all"}`))}
                    {lv && <span>{count("poziom", lv)}</span>}
                  </a>
                ))}
              </div>
            )}
            <div className="s-drops">
              <Drop
                label={t("premium.f.country")}
                value={
                  kraj ? (
                    <CountryTag
                      flag={country(kraj).flag}
                      name={country(kraj).name_pl}
                      color={country(kraj).color}
                    />
                  ) : (
                    t("premium.f.allCountries")
                  )
                }
                active={Boolean(kraj)}
              >
                <a
                  role="listitem"
                  href={href({ kraj: undefined })}
                  aria-current={!kraj ? "true" : undefined}
                  className={`s-tab${!kraj ? " is-on" : ""}`}
                >
                  {t("premium.f.allCountries")}
                </a>
                {countryList.map((c) => (
                  <a
                    key={c}
                    role="listitem"
                    href={href({ kraj: c })}
                    aria-current={kraj === c ? "true" : undefined}
                    className={`s-tab s-tab--ctry${kraj === c ? " is-on" : ""}${!count("kraj", c) ? " is-zero" : ""}`}
                    style={countryStyle(country(c).color)}
                  >
                    <span className="s-tab__flag" aria-hidden="true">
                      {country(c).flag}
                    </span>
                    {country(c).name_pl}
                    <span>{count("kraj", c)}</span>
                  </a>
                ))}
              </Drop>
              <Drop
                label={t("premium.f.category")}
                value={cat ? catLabel(cat) : t("premium.f.allCats")}
                active={Boolean(cat)}
              >
                <a
                  role="listitem"
                  href={href({ branza: undefined, spec: undefined })}
                  aria-current={!cat ? "true" : undefined}
                  className={`s-tab${!cat ? " is-on" : ""}`}
                >
                  {t("premium.f.allCats")}
                </a>
                {catList.map((c) => (
                  <a
                    key={c}
                    role="listitem"
                    href={href({ branza: c, spec: undefined })}
                    aria-current={cat === c ? "true" : undefined}
                    className={`s-tab${cat === c ? " is-on" : ""}${!count("branza", c) ? " is-zero" : ""}`}
                  >
                    {catLabel(c)}
                    <span>{count("branza", c)}</span>
                  </a>
                ))}
              </Drop>
              <Drop
                label={t("premium.f.pay")}
                value={placa ? payLabel(placa) : t("premium.f.anyPay")}
                active={Boolean(placa)}
              >
                <PayFilter
                  value={placa ?? 0}
                  pays={all
                    .filter((j) => match(j, "placa"))
                    .map((j) => j.monthly ?? j.floor ?? 0)}
                  keep={{ ...cur, placa: undefined }}
                />
              </Drop>
              {pro && cat === "it" && (
                <Drop
                  label={t("premium.f.spec")}
                  value={spec ? t(`sub.${spec}`) : t("premium.f.allSpecs")}
                  active={Boolean(spec)}
                >
                  <a
                    role="listitem"
                    href={href({ spec: undefined })}
                    aria-current={!spec ? "true" : undefined}
                    className={`s-tab${!spec ? " is-on" : ""}`}
                  >
                    {t("premium.f.allSpecs")}
                  </a>
                  {specList.map((s) => (
                    <a
                      key={s}
                      role="listitem"
                      href={href({ spec: s })}
                      aria-current={spec === s ? "true" : undefined}
                      className={`s-tab${spec === s ? " is-on" : ""}`}
                    >
                      {t(`sub.${s}`)}
                      <span>{specCount(s)}</span>
                    </a>
                  ))}
                </Drop>
              )}
            </div>
            <div className="s-checks">
              {pro ? (
                <Check
                  on={withSalary}
                  href={href({ zestawka: withSalary ? undefined : "1" })}
                >
                  {t("premium.f.withSalary")}
                </Check>
              ) : (
                <Check on={zakw} href={href({ zakw: zakw ? undefined : "1" })}>
                  {t("premium.f.acc")}
                </Check>
              )}
              <Check
                on={bezwym}
                href={href({ bezwym: bezwym ? undefined : "1" })}
              >
                {t("premium.f.noHard")}
              </Check>
              <Check
                on={bezjez}
                href={href({ bezjez: bezjez ? undefined : "1" })}
              >
                {t("premium.f.noLang")}
              </Check>
              {anyFilter && (
                <a href={clearHref} className="s-clear">
                  {t("premium.f.clear")}
                </a>
              )}
            </div>
            <div className="s-bar">
              <p className="s-count">
                <b>{n.toLocaleString("pl-PL")}</b>{" "}
                {plural(n, t("premium.offerForms"))}
              </p>
              {n > 0 && (
                <div
                  className="s-sort"
                  role="list"
                  aria-label={t("premium.f.sort")}
                >
                  {(["pay", "new"] as const).map((o) => (
                    <a
                      key={o}
                      role="listitem"
                      href={href({ sort: o === "pay" ? undefined : o })}
                      aria-current={sort === o ? "true" : undefined}
                      className={sort === o ? "is-on" : undefined}
                    >
                      {t(`premium.sort.${o}`)}
                    </a>
                  ))}
                </div>
              )}
            </div>
          </section>

          {!jobs.length ? (
            <div className="s-empty">
              <p>
                <b>{anyFilter ? t("premium.noMatch") : t("premium.empty")}</b>
              </p>
              {anyFilter && (
                <>
                  <p>{t("premium.noMatchHint")}</p>
                  <a href={clearHref} className="btn btn--primary s-cta">
                    {t("premium.f.clear")}
                  </a>
                </>
              )}
            </div>
          ) : (
            <div className="s-offers">
              {jobs.map((j, idx) => {
                const c = country(j.country);
                const mw = minWageFor(minWages, j);
                const pay = teaserPay(
                  {
                    ...(j as unknown as Teaser),
                    min_wage_amount: mw?.amount ?? null,
                    min_wage_currency: mw?.currency ?? null,
                    min_wage_period:
                      (mw?.period as Teaser["min_wage_period"]) ?? null,
                    min_wage_max: mw?.max ?? null,
                    min_wage_estimate: mw?.estimate ?? null,
                    min_wage_source: mw?.source ?? null,
                  },
                  fx.rates,
                  countries[j.country]?.hours_per_week ?? DEFAULT_HOURS,
                );
                const reqs = (j.requirements as string[] | null) ?? [];
                const f = j.facts as JobFacts | null;
                const deadline = deadlineText(j.application_deadline);
                const original = salaryView(
                  {
                    min: j.salary_min != null ? Number(j.salary_min) : null,
                    max: j.salary_max != null ? Number(j.salary_max) : null,
                    currency: j.salary_currency,
                    period: j.salary_period,
                    type: j.salary_type,
                  },
                  fx.rates,
                  countries[j.country]?.hours_per_week ?? DEFAULT_HOURS,
                )?.original;
                const apply = j.apply_url ?? j.job_url;
                const separateAd = Boolean(
                  j.job_url && j.apply_url && j.job_url !== j.apply_url,
                );
                const host = hostOf(j.job_url);
                const ct = cleanTitle(plTitle(j));
                const city = cityLabel(j.city || ct.place, c.name_pl);
                const subLabel = j.subcategory
                  ? t(subKey(j.category, j.subcategory)!)
                  : null;
                const tag =
                  subLabel &&
                  !subLabel.startsWith("sub.") &&
                  !subLabel.startsWith("cat.")
                    ? stripEmoji(subLabel)
                    : j.category && j.category !== "other"
                      ? catLabel(j.category)
                      : null;
                const rows: [string, React.ReactNode][] = [
                  [t("premium.factEmployer"), displayEmployer(j.employer_name)],
                  [t("premium.factAcc"), accommodationValue(j)],
                  [
                    t("facts.req"),
                    reqs.length > 0 ? (
                      <span className="s-reqs">
                        {reqs.map((r) => (
                          <span
                            key={r}
                            className={
                              HARD.test(r) ? "s-req s-req--hard" : "s-req"
                            }
                          >
                            {r}
                          </span>
                        ))}
                      </span>
                    ) : null,
                  ],
                  [t("facts.benefits"), benefitsText(f)],
                  [t("facts.schedule"), scheduleText(f)],
                  [t("facts.contract"), contractText(f)],
                  [t("facts.start"), startText(f)],
                ];
                if (deadline) rows.push([t("facts.deadline"), deadline]);
                // minimum branżowe tylko jako dodatek przy stawce z ogłoszenia (porównanie)
                const sector = sectorMinWage(minWages, j);
                const sectorView =
                  sector && j.salary_min != null && j.segment === "basic"
                    ? minWageView(
                        sector,
                        fx.rates,
                        countries[j.country]?.hours_per_week ?? DEFAULT_HOURS,
                      )
                    : null;
                const extra: [string, React.ReactNode][] = sectorView
                  ? [
                      [
                        t("facts.minWage"),
                        t("facts.minWageV", { v: sectorView.original }),
                      ],
                    ]
                  : [];
                const content = localContent(j);
                const shown = [...rows.filter(([, v]) => v), ...extra];
                const missing = rows
                  .filter(([, v]) => !v)
                  .map(([k]) => k.toLocaleLowerCase("pl"));
                return (
                  <article
                    key={j.id}
                    id={`o${idx}`}
                    className="s-offer s-offer--open"
                  >
                    <p className="s-offer__top">
                      <CountryTag
                        flag={c.flag}
                        name={c.name_pl}
                        color={c.color}
                      />
                      {city && <span className="s-offer__city">{city}</span>}
                    </p>
                    <h2 className="s-offer__title">{ct.title}</h2>
                    {pay.kind === "min" && (
                      <p className="s-offer__note">{t("jobs.minWage.badge")}</p>
                    )}
                    <p className={`s-offer__pay s-offer__pay--${pay.kind}`}>
                      {pay.kind === "none"
                        ? t("jobs.noSalary")
                        : pay.text.replace(/ brutto\/netto nieznane$/, "")}
                    </p>
                    {pay.kind === "min" && (
                      <p className="s-offer__note">{pay.note}</p>
                    )}
                    {original && (
                      <p className="s-offer__note">
                        {t("facts.original", { v: original })}
                      </p>
                    )}
                    {content?.summary && (
                      <p className="s-offer__summary">
                        <span className="s-offer__summary-k">
                          {t("facts.summary")}
                        </span>{" "}
                        {content.summary}
                      </p>
                    )}
                    {(tag || j.experience_level === "none") && (
                      <p className="s-offer__tags">
                        {j.experience_level === "none" && (
                          <span>{stripEmoji(t("level.none"))}</span>
                        )}
                        {tag && <span className="s-tag">{tag}</span>}
                      </p>
                    )}
                    <div className="s-offer__box">
                      {shown.length > 0 && (
                        <dl className="s-offer__facts">
                          {shown.map(([k, v]) => (
                            <div key={k}>
                              <dt>{k}</dt>
                              <dd>{v}</dd>
                            </div>
                          ))}
                        </dl>
                      )}
                      {missing.length > 0 && !content && (
                        <p className="s-offer__gap">
                          {t("facts.missing", { list: missing.join(", ") })}
                        </p>
                      )}
                    </div>
                    {content && content.sections.length > 0 && (
                      <details className="s-offer__desc">
                        <summary>{t("content.more")}</summary>
                        {content.sections.map((sec) => (
                          <section key={sec.k}>
                            <h3>{t(`content.${sec.k}`)}</h3>
                            <ul>
                              {sec.items.map((it, i) => (
                                <li key={i}>{it}</li>
                              ))}
                            </ul>
                          </section>
                        ))}
                      </details>
                    )}
                    <div className="s-offer__actions">
                      <a
                        href={apply}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn btn--primary s-cta s-apply"
                      >
                        {separateAd
                          ? t("premium.apply")
                          : t("facts.openAndApply")}
                        <Icon name="external" size={18} />
                        <span className="sr-only">{t("facts.newTab")}</span>
                      </a>
                      {separateAd && (
                        <a
                          href={j.job_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="s-adlink"
                        >
                          {t("facts.openAd")}
                          <Icon name="external" size={16} />
                          <span className="sr-only">{t("facts.newTab")}</span>
                        </a>
                      )}
                      {host && (
                        <span className="s-offer__src">
                          {t("facts.source", { host })}
                        </span>
                      )}
                      {refs.has(j.id) && (
                        <span className="s-offer__ref">
                          {t("facts.ref", { ref: String(refs.get(j.id)) })}
                        </span>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          )}
          {hits.length > jobs.length && (
            <a
              className="s-more"
              href={href({ ile: String(limit + PAGE) }).replace(
                "#oferty",
                `#o${limit}`,
              )}
            >
              {t("premium.more", {
                n: (hits.length - jobs.length).toLocaleString("pl-PL"),
              })}
            </a>
          )}
        </div>
      </main>
    </>
  );
}
