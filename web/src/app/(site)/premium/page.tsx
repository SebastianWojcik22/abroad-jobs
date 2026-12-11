import type { Metadata } from "next";
import { LoginHelp } from "@/components/LoginHelp";
import { HARD } from "@/components/Requirements";
import { accommodationText } from "@/components/AccommodationLine";
import { teaserPay } from "@/components/site/pay";
import type { Teaser } from "@/components/site/TeaserCard";
import { JobDescription } from "@/components/JobDescription";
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
} from "@/lib/filters";
import { salaryView } from "@/lib/salary";
import {
  DEFAULT_HOURS,
  getCountries,
  getFx,
  getMinWages,
  minWageFor,
  type CountrySetting,
} from "@/lib/jobs";
import { createClient } from "@/lib/supabase/server";
import { t } from "@/lib/i18n";
import { openBillingPortal } from "../kup/actions";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: { absolute: "Twoje oferty | GetBetterJob" },
  robots: { index: false, follow: false },
};

const PAGE = 40;
const noEmoji = (s: string) => s.replace(/^\S+ /, "");

type SP = {
  sekcja?: string;
  spec?: string;
  sort?: string;
  zestawka?: string;
  kraj?: string;
  poziom?: string;
  branza?: string;
  zakw?: string;
  bezwym?: string;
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
  const { data: light } = await supabase
    .from("jobs")
    .select(
      "id, country, experience_level, category, accommodation, requirements, segment, subcategory, salary_min, salary_max, salary_currency, salary_period, salary_type, published_at",
    )
    .eq("review_status", "approved")
    .order("pay_score", { ascending: false, nullsFirst: false })
    .limit(2000);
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
  // proste prace: kolejność z bazy (najlepiej płatne wg progów); specjaliści: wg pensji w zł albo daty
  const all = (light ?? [])
    .filter((j) => j.segment === seg)
    .map((j) => ({ ...j, monthly: pro ? monthly(j) : null }));
  if (pro && sort === "pay")
    all.sort((a, b) => (b.monthly ?? -1) - (a.monthly ?? -1));
  if (sort === "new")
    all.sort((a, b) =>
      (b.published_at ?? "").localeCompare(a.published_at ?? ""),
    );
  const kraj = sp.kraj && countries[sp.kraj] ? sp.kraj : null;
  const zakw = sp.zakw === "1";
  const bezwym = sp.bezwym === "1";
  const isHardFree = (r: string[] | null) =>
    !(r ?? []).some((x) => HARD.test(x));
  const match = (
    j: (typeof all)[number],
    skip?: "kraj" | "poziom" | "branza",
  ) =>
    (skip === "kraj" || !kraj || j.country === kraj) &&
    (skip === "poziom" || !level || j.experience_level === level) &&
    (skip === "branza" || !cat || j.category === cat) &&
    (!spec || j.subcategory === spec) &&
    (!withSalary || j.salary_min != null) &&
    (!zakw || j.accommodation === "included") &&
    (!bezwym || isHardFree(j.requirements));
  const hits = all.filter((j) => match(j));
  const limit = Math.min(Math.max(Number(sp.ile) || PAGE, PAGE), 400);
  const pageIds = hits.slice(0, limit).map((j) => j.id);

  // 2) pełne dane tylko dla pokazywanej strony
  const { data: full } = pageIds.length
    ? await supabase
        .from("jobs")
        .select(
          "id, title, employer_name, country, city, description, accommodation, accommodation_cost, accommodation_currency, accommodation_cost_period, salary_min, salary_max, salary_currency, salary_period, salary_type, apply_url, job_url, category, subcategory, experience_level, requirements",
        )
        .in("id", pageIds)
    : { data: [] };
  const byId = new Map((full ?? []).map((j) => [j.id, j]));
  const jobs = pageIds
    .map((id) => byId.get(id))
    .filter((j): j is NonNullable<typeof j> => Boolean(j));

  const country = (c: string): Pick<CountrySetting, "flag" | "name_pl"> =>
    countries[c] ?? { flag: "🌍", name_pl: c };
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
    poziom: level ?? undefined,
    branza: cat ?? undefined,
    zakw: zakw ? "1" : undefined,
    bezwym: bezwym ? "1" : undefined,
  };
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
            {pro
              ? `${t("premium.subPro", { n: hits.length.toLocaleString("pl-PL") })} ${t("premium.proIntro")}`
              : t("premium.sub", { n: hits.length.toLocaleString("pl-PL") })}
          </p>

          <div className="s-filters" id="oferty">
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
                    aria-current={level === lv ? "page" : undefined}
                    className={`s-tab${level === lv ? " is-on" : ""}`}
                  >
                    {noEmoji(t(`level.${lv ?? "all"}`))}
                    {lv && <span>{count("poziom", lv)}</span>}
                  </a>
                ))}
              </div>
            )}
            <div
              className="s-tabs"
              role="list"
              aria-label={t("premium.f.country")}
            >
              <a
                role="listitem"
                href={href({ kraj: undefined })}
                className={`s-tab${!kraj ? " is-on" : ""}`}
              >
                {t("premium.f.allCountries")}
              </a>
              {tally("country").map((c) => (
                <a
                  key={c}
                  role="listitem"
                  href={href({ kraj: c })}
                  className={`s-tab${kraj === c ? " is-on" : ""}`}
                >
                  {country(c).flag} {country(c).name_pl}
                  <span>{count("kraj", c)}</span>
                </a>
              ))}
            </div>
            <div
              className="s-tabs"
              role="list"
              aria-label={t("premium.f.category")}
            >
              <a
                role="listitem"
                href={href({ branza: undefined })}
                className={`s-tab${!cat ? " is-on" : ""}`}
              >
                {t("premium.f.allCats")}
              </a>
              {(pro
                ? PRO_CATS.filter((c) => tally("category").includes(c))
                : tally("category").filter((c) => c !== "other")
              ).map((c) => (
                <a
                  key={c}
                  role="listitem"
                  href={href({ branza: c })}
                  className={`s-tab${cat === c ? " is-on" : ""}`}
                >
                  {noEmoji(t(`cat.${c}`))}
                  <span>{count("branza", c)}</span>
                </a>
              ))}
            </div>
            {pro && cat === "it" && (
              <div
                className="s-tabs"
                role="list"
                aria-label={t("premium.f.spec")}
              >
                <a
                  role="listitem"
                  href={href({ spec: undefined })}
                  className={`s-tab${!spec ? " is-on" : ""}`}
                >
                  {t("premium.f.allSpecs")}
                </a>
                {IT_SUBS.filter((s) => specCount(s) > 0).map((s) => (
                  <a
                    key={s}
                    role="listitem"
                    href={href({ spec: s })}
                    className={`s-tab${spec === s ? " is-on" : ""}`}
                  >
                    {t(`sub.${s}`)}
                    <span>{specCount(s)}</span>
                  </a>
                ))}
              </div>
            )}
            {pro && (
              <div
                className="s-tabs"
                role="list"
                aria-label={t("premium.f.sort")}
              >
                {(["pay", "new"] as const).map((o) => (
                  <a
                    key={o}
                    role="listitem"
                    href={href({ sort: o === "pay" ? undefined : o })}
                    className={`s-tab${sort === o ? " is-on" : ""}`}
                  >
                    {t(`premium.sort.${o}`)}
                  </a>
                ))}
              </div>
            )}
            <div className="s-toggles">
              {pro && (
                <a
                  href={href({ zestawka: withSalary ? undefined : "1" })}
                  className={`s-toggle${withSalary ? " is-on" : ""}`}
                >
                  {withSalary ? "✓ " : ""}
                  {t("premium.f.withSalary")}
                </a>
              )}
              {!pro && (
                <a
                  href={href({ zakw: zakw ? undefined : "1" })}
                  className={`s-toggle${zakw ? " is-on" : ""}`}
                >
                  {zakw ? "✓ " : ""}
                  {t("premium.f.acc")}
                </a>
              )}
              <a
                href={href({ bezwym: bezwym ? undefined : "1" })}
                className={`s-toggle${bezwym ? " is-on" : ""}`}
              >
                {bezwym ? "✓ " : ""}
                {t("premium.f.noHard")}
              </a>
              {anyFilter && (
                <a href={clearHref} className="s-toggle s-toggle--clear">
                  {t("premium.f.clear")}
                </a>
              )}
            </div>
          </div>

          {!jobs.length ? (
            <p className="s-sub">
              {anyFilter ? t("premium.noMatch") : t("premium.empty")}
            </p>
          ) : (
            <div className="s-offers">
              {jobs.map((j) => {
                const c = country(j.country);
                const mw = minWageFor(minWages, j);
                const pay = teaserPay(
                  {
                    ...(j as unknown as Teaser),
                    min_wage_amount: mw?.amount ?? null,
                    min_wage_currency: mw?.currency ?? null,
                    min_wage_period:
                      (mw?.period as Teaser["min_wage_period"]) ?? null,
                  },
                  fx.rates,
                  countries[j.country]?.hours_per_week ?? DEFAULT_HOURS,
                );
                const city = j.city && j.city !== c.name_pl ? j.city : null;
                const reqs = (j.requirements as string[] | null) ?? [];
                return (
                  <article key={j.id} className="s-offer s-offer--open">
                    <span className="s-offer__top">
                      <span className="s-offer__flag" aria-hidden="true">
                        {c.flag}
                      </span>
                      {c.name_pl}
                      {city && <span className="s-muted"> · {city}</span>}
                      {j.category && j.category !== "other" && (
                        <span className="s-muted">
                          {" "}
                          · {noEmoji(t(`cat.${j.category}`))}
                          {j.subcategory
                            ? ` · ${noEmoji(t(subKey(j.category, j.subcategory)!))}`
                            : ""}
                        </span>
                      )}
                    </span>
                    <h2 className="s-offer__title">{j.title}</h2>
                    <span className={`s-offer__pay s-offer__pay--${pay.kind}`}>
                      {pay.kind === "none"
                        ? t("jobs.noSalary")
                        : pay.text.replace(/ brutto\/netto nieznane$/, "")}
                    </span>
                    {pay.kind === "min" && (
                      <span className="s-offer__note">
                        {t("jobs.minWage.note")}
                      </span>
                    )}
                    {(j.experience_level === "none" ||
                      j.accommodation === "included") && (
                      <span className="s-offer__tags">
                        {j.experience_level === "none" && (
                          <span>{noEmoji(t("level.none"))}</span>
                        )}
                        {j.accommodation === "included" && (
                          <span>{t("site.accIncluded")}</span>
                        )}
                      </span>
                    )}
                    <dl className="s-offer__facts">
                      <div>
                        <dt>{t("premium.factEmployer")}</dt>
                        <dd>{j.employer_name}</dd>
                      </div>
                      <div>
                        <dt>{t("premium.factAcc")}</dt>
                        <dd>{accommodationText(j)}</dd>
                      </div>
                    </dl>
                    {reqs.length > 0 && (
                      <p className="s-reqs" aria-label={t("jobs.requirements")}>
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
                      </p>
                    )}
                    {j.description && (
                      <details className="s-desc">
                        <summary>{t("jobs.description")}</summary>
                        <JobDescription
                          text={j.description}
                          title={j.title}
                          employer={j.employer_name}
                        />
                      </details>
                    )}
                    <a
                      href={j.apply_url ?? j.job_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn btn--primary s-cta s-apply"
                    >
                      {t("premium.apply")}
                    </a>
                  </article>
                );
              })}
            </div>
          )}
          {hits.length > jobs.length && (
            <a
              className="s-more"
              href={href({ ile: String(limit + PAGE) }).replace("#oferty", "")}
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
