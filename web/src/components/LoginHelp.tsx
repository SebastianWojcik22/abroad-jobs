import { CONTACT_EMAIL } from "@/lib/contact";
import { t } from "@/lib/i18n";

/** Rozwijana pomoc „Nie możesz się zalogować?” – na stronie logowania i w strefie premium. */
export function LoginHelp() {
  return (
    <details className="mt-6 rounded-2xl border border-border bg-card p-4 text-sm">
      <summary className="cursor-pointer text-base font-semibold">
        {t("help.title")}
      </summary>
      <ol className="mt-3 list-decimal space-y-2 pl-5 text-muted">
        <li>{t("help.1")}</li>
        <li>{t("help.2")}</li>
        <li>{t("help.3")}</li>
        <li>
          {t("help.4")}{" "}
          <a
            href={`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent(t("help.subject"))}`}
            className="font-semibold text-accent underline"
          >
            {CONTACT_EMAIL}
          </a>
          {t("help.4b")}
        </li>
      </ol>
    </details>
  );
}
