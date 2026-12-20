import type { Metadata } from 'next';
import { LegalPage, Seller } from '@/components/site/LegalPage';
import { CONTACT_EMAIL, SELLER_ADDRESS, SELLER_NAME } from '@/lib/contact';

export const metadata: Metadata = {
  title: { absolute: 'Polityka prywatności | GetBetterJob' },
  alternates: { canonical: '/polityka-prywatnosci' },
  robots: { index: true, follow: true },
};

/** RODO: kto, jakie dane, po co, komu, jak długo, prawa. Lista dostawców = USLUGI.md. */
export default function Privacy() {
  const mail = <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>;
  return (
    <LegalPage title="Polityka prywatności" updated="20 grudnia 2026 r.">
      <section>
        <h2>1. Administrator danych</h2>
        <p>
          Administratorem Twoich danych jest: <Seller name={SELLER_NAME} address={SELLER_ADDRESS} email={CONTACT_EMAIL} />. W sprawach
          danych osobowych pisz na {mail}.
        </p>
      </section>

      <section>
        <h2>2. Jakie dane zbieramy i po co</h2>
        <ul>
          <li>
            <b>Adres e-mail</b>: do logowania (kod jednorazowy) i obsługi subskrypcji. Podstawa: wykonanie umowy (art. 6 ust. 1 lit. b
            RODO).
          </li>
          <li>
            <b>Dane płatności</b> (imię i nazwisko na karcie, kraj, status subskrypcji): przetwarza je Stripe. My dostajemy tylko e-mail,
            status i daty subskrypcji. Nie widzimy numeru karty. Podstawa: umowa oraz obowiązki księgowe i podatkowe (art. 6 ust. 1 lit. b i
            c).
          </li>
          <li>
            <b>Korespondencja</b>: gdy do nas piszesz, przetwarzamy treść wiadomości, żeby odpowiedzieć. Podstawa: nasz uzasadniony interes
            (art. 6 ust. 1 lit. f).
          </li>
          <li>
            <b>Dane techniczne</b> (adres IP, logi serwera): do bezpieczeństwa i ochrony przed nadużyciami. Podstawa: uzasadniony interes
            (art. 6 ust. 1 lit. f).
          </li>
          <li>
            <b>Statystyki odwiedzin</b> (Vercel Web Analytics): liczymy, ile osób odwiedza stronę, z jakich stron przychodzą i jakiego
            urządzenia używają. Dane są zbiorcze i anonimowe, bez plików cookies i bez rozpoznawania konkretnej osoby. Podstawa: nasz
            uzasadniony interes, czyli ulepszanie strony (art. 6 ust. 1 lit. f).
          </li>
        </ul>
        <p>Nie profilujemy Cię, nie sprzedajemy danych i nie wysyłamy reklam bez Twojej zgody.</p>
      </section>

      <section>
        <h2>3. Pliki cookies</h2>
        <p>
          Używamy wyłącznie niezbędnych plików cookies, które utrzymują Twoją sesję logowania. Bez nich strefa subskrybenta nie działałaby.
          Nie używamy cookies reklamowych ani śledzących.
        </p>
      </section>

      <section>
        <h2>4. Komu powierzamy dane</h2>
        <p>Korzystamy z dostawców, którzy przetwarzają dane w naszym imieniu, na podstawie umów powierzenia:</p>
        <ul>
          <li>Stripe (płatności),</li>
          <li>Supabase (baza danych i logowanie, serwery w UE),</li>
          <li>Vercel (hosting strony i anonimowe statystyki odwiedzin),</li>
          <li>Resend (wysyłka maili z kodem logowania, serwery w UE),</li>
          <li>ImprovMX i Google (obsługa skrzynki kontaktowej).</li>
        </ul>
        <p>
          Część z nich to firmy z USA. Przekazanie danych poza EOG odbywa się na podstawie decyzji Komisji Europejskiej (EU-US Data Privacy
          Framework) lub standardowych klauzul umownych.
        </p>
      </section>

      <section>
        <h2>5. Jak długo przechowujemy dane</h2>
        <ul>
          <li>dane konta i subskrypcji: przez czas subskrypcji i do 12 miesięcy po jej zakończeniu,</li>
          <li>dokumenty płatności: 5 lat od końca roku, w którym nastąpiła płatność (przepisy podatkowe),</li>
          <li>korespondencję: do 12 miesięcy od zakończenia sprawy.</li>
        </ul>
      </section>

      <section>
        <h2>6. Twoje prawa</h2>
        <p>
          Masz prawo do dostępu do danych, ich sprostowania, usunięcia, ograniczenia przetwarzania, przeniesienia oraz sprzeciwu. Napisz na{' '}
          {mail}, odpowiemy w ciągu miesiąca. Możesz też złożyć skargę do Prezesa Urzędu Ochrony Danych Osobowych (uodo.gov.pl).
        </p>
        <p>Podanie e-maila jest dobrowolne, ale bez niego nie da się kupić ani używać dostępu.</p>
      </section>
    </LegalPage>
  );
}
