import { t } from "@/lib/i18n";

/** Prosty pasek z logo dla podstron (premium, regulamin, polityka). `right` – opcjonalny element po prawej. */
export function SiteHead({ right }: { right?: React.ReactNode }) {
  return (
    <header className="s-ph">
      <div className="wrap s-ph__bar">
        <a className="s-ph__logo" href="/pl">
          <span className="mark mark--initial" aria-hidden="true">
            G
          </span>
          {t("site.brand")}
        </a>
        {right}
      </div>
    </header>
  );
}
