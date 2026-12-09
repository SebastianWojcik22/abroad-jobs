import Link from "next/link";
import { AccommodationLine } from "@/components/AccommodationLine";
import { LoginHelp } from "@/components/LoginHelp";
import { SalaryLine } from "@/components/SalaryLine";
import { shortDescription } from "@/lib/content";
import {
  DEFAULT_HOURS,
  getCountries,
  getFx,
  getMinWages,
  minWageFor,
} from "@/lib/jobs";
import { createClient } from "@/lib/supabase/server";
import { t } from "@/lib/i18n";
import { openBillingPortal } from "../(site)/kup/actions";

export const dynamic = "force-dynamic";

export default async function PremiumPage() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    return (
      <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-4 px-5">
        <p className="text-lg">{t("premium.loggedOut")}</p>
        <Link
          href="/login?next=/premium"
          className="flex h-14 items-center justify-center rounded-2xl bg-accent text-lg font-bold text-white dark:text-black"
        >
          {t("login.title")}
        </Link>
        <Link href="/kup" className="text-center text-accent underline">
          {t("site.ctaShort")}
        </Link>
        <LoginHelp />
      </main>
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
      <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-5">
        <p className="text-lg">{t("premium.paywall")}</p>
        <Link
          href="/kup"
          className="mt-4 flex h-14 items-center justify-center rounded-2xl bg-accent text-lg font-bold text-white dark:text-black"
        >
          {t("site.ctaShort")}
        </Link>
        <p className="mt-6 text-sm text-muted">
          {t("premium.otherEmail", { email: user.email ?? "" })}{" "}
          <Link href="/login?next=/premium" className="text-accent underline">
            {t("premium.otherEmailCta")}
          </Link>
        </p>
        <LoginHelp />
      </main>
    );
  }
  const { data: jobs } = await supabase
    .from("jobs")
    .select(
      "id, title, employer_name, country, city, description, start_date, accommodation, accommodation_cost, accommodation_currency, accommodation_cost_period, salary_min, salary_max, salary_currency, salary_period, salary_type, apply_url, job_url, pay_score, category",
    )
    .eq("review_status", "approved")
    .order("pay_score", { ascending: false, nullsFirst: false })
    .limit(200);

  return (
    <main className="mx-auto max-w-2xl px-4 pt-[max(1.5rem,env(safe-area-inset-top))] pb-16">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h1 className="text-2xl font-extrabold">{t("premium.title")}</h1>
        <form action={openBillingPortal}>
          <button className="text-xs text-muted underline">
            {t("premium.manage")}
          </button>
        </form>
      </div>
      {!jobs?.length ? (
        <p className="rounded-2xl border border-border bg-card p-4 text-muted">
          {t("premium.empty")}
        </p>
      ) : (
        <ul className="flex flex-col gap-3">
          {jobs.map((j) => {
            const c = countries[j.country];
            return (
              <li
                key={j.id}
                className="rounded-2xl border border-border bg-card p-4 shadow-sm"
              >
                <p className="text-sm text-muted">
                  {c?.flag ?? "🌍"} {c?.name_pl ?? j.country}
                  {j.city ? ` · ${j.city}` : ""}
                </p>
                <h2 className="mt-0.5 text-lg leading-snug font-semibold">
                  {j.title}
                </h2>
                <div className="mt-2">
                  <SalaryLine
                    salary={{
                      min: j.salary_min != null ? Number(j.salary_min) : null,
                      max: j.salary_max != null ? Number(j.salary_max) : null,
                      currency: j.salary_currency,
                      period: j.salary_period,
                      type: j.salary_type,
                    }}
                    rates={fx.rates}
                    hours={c?.hours_per_week ?? DEFAULT_HOURS}
                    minWage={minWageFor(minWages, j)}
                  />
                </div>
                <AccommodationLine job={j} className="mt-1 text-sm" />
                <p className="mt-1 text-sm text-muted">
                  {t("premium.employer", { name: j.employer_name })}
                </p>
                <details className="mt-2">
                  <summary className="cursor-pointer text-sm font-medium">
                    {t("jobs.description")}
                  </summary>
                  <p className="mt-2 text-sm whitespace-pre-line">
                    {shortDescription(j.description, 1500)}
                  </p>
                </details>
                <a
                  href={j.apply_url ?? j.job_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-3 flex h-12 items-center justify-center rounded-xl bg-accent text-base font-semibold text-white dark:text-black"
                >
                  {t("premium.apply")}
                </a>
              </li>
            );
          })}
        </ul>
      )}
    </main>
  );
}
