import type { Metadata } from "next";
import { LegalPage, Seller } from "@/components/site/LegalPage";
import { PRICE_LABEL } from "@/lib/billing";
import { CONTACT_EMAIL, SELLER_ADDRESS, SELLER_NAME } from "@/lib/contact";

export const metadata: Metadata = {
  title: { absolute: "Regulamin | GetBetterJob" },
  alternates: { canonical: "/regulamin" },
  robots: { index: true, follow: true },
};

/** Treść do przejrzenia przez prawnika przed kampaniami (LEGAL_NOTES.md). Dane sprzedawcy: zmienne SELLER_* w Vercelu. */
export default function Terms() {
  const mail = <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>;
  return (
    <LegalPage title="Regulamin" updated="9 grudnia 2026 r.">
      <section>
        <h2>1. Kto prowadzi serwis</h2>
        <p>
          Serwis GetBetterJob (getbetterjob.eu) prowadzi:{" "}
          <Seller
            name={SELLER_NAME}
            address={SELLER_ADDRESS}
            email={CONTACT_EMAIL}
          />{" "}
          (dalej: „my”).
        </p>
      </section>

      <section>
        <h2>2. Czym jest serwis</h2>
        <ol>
          <li>
            Udostępniamy zestawienie ofert pracy za granicą zebranych z
            publicznych źródeł (państwowe urzędy pracy, agencje zatrudnienia,
            pracodawcy). Każda oferta ma link do źródła.
          </li>
          <li>
            <b>Nie jesteśmy agencją zatrudnienia</b> i nie pośredniczymy w
            zatrudnieniu. Nie pobieramy opłat za znalezienie pracy. Aplikujesz
            bezpośrednio u pracodawcy lub agencji, a warunki pracy ustalają
            wyłącznie oni.
          </li>
          <li>
            Kwoty w złotówkach są orientacyjne: przeliczamy je po kursie NBP i
            podajemy brutto, chyba że oferta mówi inaczej. Nie gwarantujemy
            zatrudnienia ani tego, że oferta jest nadal aktualna u źródła.
          </li>
        </ol>
      </section>

      <section>
        <h2>3. Dostęp płatny (subskrypcja)</h2>
        <ol>
          <li>
            Pełne dane ofert (nazwa pracodawcy, link do zgłoszenia, opis) są
            dostępne w ramach subskrypcji za {PRICE_LABEL} brutto. Cena jest
            widoczna przed zapłatą.
          </li>
          <li>
            Subskrypcja odnawia się automatycznie co miesiąc, aż ją anulujesz.
            Anulujesz w każdej chwili przez „Zarządzaj subskrypcją” w strefie
            subskrybenta albo pisząc na {mail}. Dostęp trwa do końca opłaconego
            miesiąca.
          </li>
          <li>
            Płatności obsługuje Stripe. Nie przechowujemy danych kart
            płatniczych.
          </li>
          <li>
            Dostęp jest przypisany do adresu e-mail podanego przy płatności. Na
            innym urządzeniu logujesz się tym adresem, kodem wysłanym mailem.
            Dostępu nie wolno udostępniać innym osobom ani masowo kopiować
            treści serwisu.
          </li>
        </ol>
      </section>

      <section>
        <h2>4. Zwrot pieniędzy i odstąpienie od umowy</h2>
        <ol>
          <li>
            <b>Gwarancja 7 dni:</b> w ciągu 7 dni od pierwszej płatności możesz
            poprosić o zwrot całej kwoty bez podawania przyczyny. Napisz na{" "}
            {mail} z adresu użytego przy zakupie. Zwrot trafia na tę samą metodę
            płatności, a dostęp kończy się z chwilą zwrotu. Gwarancja dotyczy
            pierwszej płatności jednej osoby.
          </li>
          <li>
            Dostęp to treść cyfrowa udostępniana od razu po płatności. Przy
            zakupie prosisz o natychmiastowy dostęp i przyjmujesz do wiadomości,
            że tracisz ustawowe 14-dniowe prawo odstąpienia od umowy (art. 38
            pkt 13 ustawy o prawach konsumenta). Gwarancja 7 dni z punktu 1
            obowiązuje niezależnie od tego.
          </li>
        </ol>
      </section>

      <section>
        <h2>5. Reklamacje</h2>
        <p>
          Jeśli coś nie działa, napisz na {mail}: opisz problem i podaj e-mail z
          zakupu. Odpowiemy w ciągu 14 dni. Konsument może też skorzystać z
          bezpłatnej pomocy miejskiego lub powiatowego rzecznika konsumentów.
        </p>
      </section>

      <section>
        <h2>6. Dane osobowe</h2>
        <p>
          Zasady przetwarzania danych opisuje{" "}
          <a href="/polityka-prywatnosci">Polityka prywatności</a>.
        </p>
      </section>

      <section>
        <h2>7. Zmiany regulaminu</h2>
        <p>
          O zmianach regulaminu informujemy mailem co najmniej 14 dni wcześniej.
          Jeśli się nie zgadzasz, możesz anulować subskrypcję przed wejściem
          zmian w życie. W sprawach nieuregulowanych stosuje się prawo polskie.
        </p>
      </section>
    </LegalPage>
  );
}
