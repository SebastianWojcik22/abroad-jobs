import { SiteHead } from "./SiteHead";

/** Wspólny układ stron prawnych: czytelna kolumna, numerowane sekcje, małe linki na dole. */
export function LegalPage({
  title,
  updated,
  children,
}: {
  title: string;
  updated: string;
  children: React.ReactNode;
}) {
  return (
    <>
      <SiteHead />
      <main className="s-docmain">
        <div className="wrap s-doc">
          <h1>{title}</h1>
          <p className="s-doc__date">Obowiązuje od {updated}</p>
          {children}
          <p className="s-doc__links">
            <a href="/regulamin">Regulamin</a> ·{" "}
            <a href="/polityka-prywatnosci">Polityka prywatności</a> ·{" "}
            <a href="/pl">Strona główna</a>
          </p>
        </div>
      </main>
    </>
  );
}

export function Seller({
  name,
  address,
  email,
}: {
  name: string;
  address: string;
  email: string;
}) {
  return (
    <>
      {name ||
        "osoba fizyczna prowadząca działalność nierejestrowaną pod nazwą GetBetterJob"}
      {address ? `, adres do korespondencji: ${address}` : ""}, e-mail:{" "}
      <a href={`mailto:${email}`}>{email}</a>
    </>
  );
}
