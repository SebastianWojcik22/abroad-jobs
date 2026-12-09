import type { Metadata } from "next";
import Link from "next/link";
import { PRICE_LABEL, siteUrl, stripeConfigured } from "@/lib/billing";
import { createClient } from "@/lib/supabase/server";
import { plural, t } from "@/lib/i18n";
import { dailyBelow, fmtInt, getSiteStats } from "@/components/site/stats";
import { startCheckout } from "./actions";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl()),
  title: { absolute: t("buy.metaTitle", { price: PRICE_LABEL }) },
  description: t("buy.metaDescription"),
  alternates: { canonical: "/kup" },
  robots: { index: true, follow: true },
};

export default async function BuyPage({
  searchParams,
}: {
  searchParams: Promise<{ soon?: string }>;
}) {
  const sp = await searchParams;
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  const ready = stripeConfigured();
  const [amount, per] = PRICE_LABEL.split("/");
  const s = await getSiteStats(supabase);
  const big = s !== null && s.with_salary >= 20;
  const offers = big
    ? {
        n: fmtInt(s.with_salary),
        offers: plural(s.with_salary, t("site.num.offers")),
      }
    : null;
  const daily = dailyBelow();
  const feature = (n: number) =>
    offers && n === 1
      ? t("buy.f1n", offers)
      : big && n === 3
        ? t("buy.f3n", {
            employers: `${fmtInt(s.employers)} ${plural(s.employers, t("site.num.employers"))}`,
          })
        : t(`buy.f${n}`);
  return (
    <main className="wrap s-buy" id="top">
      <Link href="/pl" className="s-back">
        {t("buy.back")}
      </Link>
      <h1>{offers ? t("buy.titleN", offers) : t("buy.title")}</h1>
      <div className="s-plan">
        <p className="s-plan__price">{amount}</p>
        <p className="s-plan__per">
          {per ? `/${per} · ` : ""}
          {daily ? `${t("site.daily", { n: daily })} ${t("buy.daily")} · ` : ""}
          {t("buy.perMonth")}
        </p>
        <ul>
          {[1, 2, 3, 4, 5].map((n) => (
            <li key={n}>
              <span aria-hidden="true">✓</span>
              {feature(n)}
            </li>
          ))}
        </ul>
        {!ready || sp.soon ? (
          <p className="s-soon">{t("buy.soon")}</p>
        ) : (
          <>
            <form action={startCheckout}>
              <button className="btn btn--primary s-cta">{t("buy.go")}</button>
            </form>
            {!user && (
              <p className="s-plan__after">
                {t("buy.noAccount")}{" "}
                <a href="/login?next=/premium">{t("buy.haveAccess")}</a>
              </p>
            )}
          </>
        )}
      </div>
      <div className="s-guarantee">
        <span aria-hidden="true">🛡️</span>
        <span>
          <b>{t("buy.guarantee")}</b>
          {t("buy.guarantee.p")}
        </span>
      </div>
      <p className="s-legal-dark">
        {t("buy.legal")} <a href="/regulamin">{t("site.footer.terms")}</a> ·{" "}
        <a href="/polityka-prywatnosci">{t("site.footer.privacy")}</a>
      </p>
    </main>
  );
}
