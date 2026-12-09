import { CONTACT_EMAIL } from "@/lib/contact";
import Link from "next/link";

export const metadata = { title: "Regulamin" };

/** Wersja robocza – do sprawdzenia z prawnikiem (LEGAL_NOTES.md). */
const contact = CONTACT_EMAIL;

export default function Terms() {
  return (
    <main className="mx-auto max-w-2xl px-5 py-10 text-sm leading-relaxed">
      <Link href="/pl" className="text-accent">
        ← Strona główna
      </Link>
      <h1 className="mt-4 mb-4 text-2xl font-bold">
        Regulamin (wersja robocza)
      </h1>
      <ol className="list-decimal space-y-2 pl-5">
        <li>
          Serwis udostępnia zebrane z publicznych źródeł informacje o ofertach
          pracy za granicą. Nie jest agencją zatrudnienia, nie pośredniczy w
          zatrudnieniu i nie pobiera opłat za znalezienie pracy.
        </li>
        <li>
          Opłata subskrypcyjna dotyczy dostępu do treści cyfrowych (zestawień
          ofert). Subskrypcja odnawia się co miesiąc i można ją anulować w
          każdej chwili w panelu płatności.
        </li>
        <li>
          Oferty pochodzą od agencji zatrudnienia i państwowych urzędów pracy;
          każda zawiera link do źródła. Warunki zatrudnienia ustala wyłącznie
          pracodawca lub agencja.
        </li>
        <li>
          Kwoty przeliczone na złote są orientacyjne (brutto, kurs NBP z
          podanego dnia). Serwis nie gwarantuje zatrudnienia ani aktualności
          oferty u źródła.
        </li>
        <li>
          Gwarancja zwrotu: w ciągu 7 dni od pierwszej płatności możesz poprosić
          o zwrot całej kwoty bez podawania przyczyny, pisząc{" "}
          {contact ? (
            <a href={`mailto:${contact}`}>na {contact}</a>
          ) : (
            "na adres kontaktowy z potwierdzenia płatności"
          )}
          . Zwrot trafia na tę samą metodę płatności, a dostęp kończy się z
          chwilą zwrotu. Gwarancja dotyczy pierwszej płatności jednej osoby.
        </li>
        <li>
          Płatności obsługuje Stripe. Serwis nie przechowuje danych kart
          płatniczych.
        </li>
        <li>
          Dane osobowe: adres e-mail służy do logowania i obsługi subskrypcji.
        </li>
      </ol>
    </main>
  );
}
