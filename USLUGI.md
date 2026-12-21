# Usługi, konta i klucze – mapa projektu

Jedno miejsce, gdzie jest **wszystko**: skąd domena, gdzie hosting, jakie klucze i gdzie są wpisane.
**Same klucze nigdy tu nie trafiają** – tylko ich nazwy i miejsce. Kopię kluczy trzymaj w menedżerze haseł
(np. Bitwarden – darmowy, działa na telefonie).

> Zasada: każda nowa usługa, konto albo klucz → dopisz tutaj w tym samym PR.

Ostatnia aktualizacja: 2026-12-09 (wieczór)

---

## 1. Domena – Porkbun

| Co | Wartość |
|---|---|
| Domena | `getbetterjob.eu` |
| Rejestrator | **Porkbun** – https://porkbun.com/account/domainsSpeedy |
| Kupiona | 2026-12-09, ważna do **2027-12-09**, auto-odnawianie **włączone** (~6 USD/rok) |
| Rejestrant | osoba prywatna; dane w WHOIS ukryte (rejestr .eu ukrywa dane osób prywatnych) |
| Nameservery | `ns1.vercel-dns.com`, `ns2.vercel-dns.com` → DNS-em zarządza **Vercel** |

OVH: dwie próby zakupu odrzucone (problem z weryfikacją danych). **Do zrobienia:** jeśli OVH pobrało pieniądze – zażądać zwrotu.

## 2. DNS – Vercel

Panel: Vercel → **Domains** → `getbetterjob.eu` → **DNS Records**

| Typ | Nazwa | Wartość | Po co |
|---|---|---|---|
| ALIAS / CAA | (automatyczne) | – | Vercel: strona + certyfikat SSL |
| TXT | `resend._domainkey` | klucz DKIM z Resend (`p=MIGfMA…`) | poczta: podpis maili |
| CNAME | `rsend` | `rsend-euw1.forge.rmta.net` | poczta: wysyłka (Resend) |
| CNAME | `send` | `send.forge.rmta.net` | poczta: wysyłka (Resend) |
| TXT | `_dmarc` | `v=DMARC1; p=none;` | poczta: ochrona przed podszywaniem |
| MX | (puste) | `mx1.improvmx.com` (10), `mx2.improvmx.com` (20) | poczta przychodząca → ImprovMX |
| TXT | (puste) | `v=spf1 include:spf.improvmx.com ~all` | poczta przychodząca: SPF |

## 3. Hosting strony – Vercel

| Co | Wartość |
|---|---|
| Projekt | `abroad-jobs` – https://vercel.com/sebastianwojcikcontact22-2149s-projects/abroad-jobs |
| Adres główny | **https://getbetterjob.eu** (www → przekierowanie 308 na adres bez www) |
| Adres zapasowy | https://abroad-jobs.vercel.app |
| Wdrożenia | automatycznie po merge do `main`; podgląd dla każdego PR |

**Zmienne środowiskowe (Settings → Environment Variables):**

| Nazwa | Skąd | Tajna? |
|---|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | Supabase → Project Settings → API | nie |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Supabase → Project Settings → API Keys → Publishable | nie |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase → API Keys → **Secret** | **TAK** |
| `STRIPE_SECRET_KEY` | Stripe → API keys → klucz „vercel” | **TAK** |
| `STRIPE_PRICE_ID` | Stripe → produkt → cena (`price_1UkoeRBhOq85Bsf1KwY84PA7`) | nie |
| `STRIPE_WEBHOOK_SECRET` | Stripe → Webhooks → „getbetterjob” → Signing secret | **TAK** |
| `NEXT_PUBLIC_SITE_URL` | opcjonalna; domyślnie `https://getbetterjob.eu` | nie |
| `SELLER_NAME` | opcjonalna; nazwa sprzedawcy w regulaminie i polityce prywatności (puste = „osoba fizyczna prowadząca działalność nierejestrowaną pod nazwą GetBetterJob”) | nie |
| `SELLER_ADDRESS` | opcjonalna; adres do korespondencji w regulaminie (np. wirtualne biuro). Puste = adres nie jest pokazywany | nie |

Po każdej zmianie zmiennych: **Deployments → ⋯ → Redeploy**.

**Statystyki odwiedzin – Vercel Web Analytics** (od 20.12.2026, pakiet `@vercel/analytics`, tylko strona publiczna, bez panelu):

| Co | Wartość |
|---|---|
| Włączenie | Vercel → projekt `abroad-jobs` → **Analytics** → **Enable** (jednorazowo, właściciel) |
| Gdzie oglądać | Vercel → projekt → **Analytics** (odwiedziny, strony, skąd przychodzą, urządzenia) |
| Koszt | 0 zł: plan Hobby ma 50 000 zdarzeń/mies. Po przekroczeniu zbieranie pauzuje (bez dopłat) |
| Klucz / zmienne | brak |
| Cookies | brak; dane zbiorcze i anonimowe (opisane w polityce prywatności) |
| Ograniczenie Hobby | bez zdarzeń własnych i parametrów UTM: rolki rozróżniamy osobnymi adresami stron, nie UTM |

## 4. Baza danych i logowanie – Supabase

| Co | Wartość |
|---|---|
| Projekt | `ifxqwztkmxyrjtqrnlbn` – https://supabase.com/dashboard/project/ifxqwztkmxyrjtqrnlbn |
| Migracje | `supabase/migrations/` → po merge do `main` workflow „Migracje bazy (produkcja)” |
| Kopie zapasowe | każdy deploy migracji robi dump bazy (GitHub → Actions → artefakt, 30 dni) |

**Ustawienia logowania (Authentication):**

| Gdzie | Ustawienie |
|---|---|
| SMTP | własny: Resend – host `smtp.resend.com`, port `465`, user `resend`, hasło = klucz Resend „supabase-smtp”, nadawca `noreply@getbetterjob.eu` („GetBetterJob”) |
| URL Configuration | Site URL `https://getbetterjob.eu`; Redirect URLs: `https://getbetterjob.eu/**`, `https://www.getbetterjob.eu/**`, `https://abroad-jobs.vercel.app/**` |
| Templates → Magic Link | mail z 6-cyfrowym kodem (`{{ .Token }}`) + link |
| Rate Limits | wysyłka maili: 100/godz. |

Bez własnego SMTP Supabase wysyła maile **tylko do członków zespołu** i kilka na godzinę – klienci nie mogliby się logować.

## 5. Poczta wysyłkowa – Resend

| Co | Wartość |
|---|---|
| Panel | https://resend.com/domains |
| Domena | `getbetterjob.eu`, region **Ireland (eu-west-1)**, status Verified |
| Klucze API | `supabase-smtp` (Sending access, tylko getbetterjob.eu) – wpisany w Supabase SMTP. Pierwszy klucz z ekranu powitalnego – **nieużywany, do usunięcia** |
| Darmowy limit | 3000 maili/mies., 100/dzień |

## 5a. Poczta przychodząca – ImprovMX (darmowy)

| Co | Wartość |
|---|---|
| Panel | https://app.improvmx.com |
| Działanie | każdy adres `*@getbetterjob.eu` (np. **kontakt@getbetterjob.eu**) → przekierowanie na Gmail właściciela |
| Mail kontaktowy na stronie | `kontakt@getbetterjob.eu` (w kodzie `web/src/lib/contact.ts`, nadpisywalny zmienną `NEXT_PUBLIC_CONTACT_EMAIL`) |
| Odpowiadanie jako kontakt@ | Gmail → Ustawienia → Konta → „Wyślij jako” przez SMTP Resend (`smtp.resend.com`, 465, user `resend`, hasło = osobny klucz Resend „gmail-send-as”) – **do zrobienia** |

## 6. Płatności – Stripe (tryb LIVE)

| Co | Wartość |
|---|---|
| Panel | https://dashboard.stripe.com |
| Nazwa konta / publiczna | **GetBetterJob** (dawniej „Facebook” – zmienione) |
| Dane publiczne | Settings → Public details: nazwa GetBetterJob, bez adresu i telefonu |
| Produkt | `prod_VmNPe2ywCoF5qr` – „GetBetterJob – dostęp”, kategoria podatkowa `txcd_10000000` |
| Cena | `price_1UkoeRBhOq85Bsf1KwY84PA7` – **59 PLN / miesiąc**, podatek wliczony |
| Klucz API | „vercel” – *Full access except sensitive operations* (bez wypłat) → w Vercelu |
| Webhook | „getbetterjob” → `https://abroad-jobs.vercel.app/api/stripe/webhook`, payload Snapshot, API `2026-11-18.endive`, zdarzenia: `checkout.session.completed`, `customer.subscription.updated`, `customer.subscription.deleted` |
| Portal klienta | Settings → Billing → Customer portal – **do zapisania** (anulowanie przez klienta) |

## 7. Kod i automaty – GitHub

| Co | Wartość |
|---|---|
| Repo | https://github.com/SebastianWojcik22/abroad-jobs (prywatne) |
| Sekrety Actions | `SUPABASE_DB_URL`, `DATABASE_URL`, `ANTHROPIC_API_KEY`, `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `KRAZ_API_KEY` |
| Workflowy | CI (testy), Migracje bazy (produkcja), Zadania dzienne (pobieranie, tłumaczenie tytułów, opis oferty po polsku z kontrolą, kontrola ofert), Nocny przegląd ofert |

## 7a. Tłumaczenia i opisy ofert z kontrolą – Anthropic (Claude API)

| Co | Wartość |
|---|---|
| Konto | https://console.anthropic.com (konto API, osobne od claude.ai; płatność z góry: 5 $ wystarczy na kilka miesięcy) |
| Klucz | sekret Actions `ANTHROPIC_API_KEY` (bez klucza kroki „Polskie tytuły” i „Opis oferty” tylko liczą oferty, a nowe oferty nie są publikowane) |
| Użycie | „Zadania dzienne”, model Claude Haiku 5.5: `python -m app translate` (tytuły z obcych źródeł) i `python -m app localize` (opis oferty po polsku + kontrola ze źródłem przed publikacją) |
| Koszt | ok. 0,001 $ za ofertę (opis + kontrola); na start (ok. 1 400 ofert) ok. 1–2 $, potem ok. 1–3 $/mies. Zużycie tokenów: log kroku („usage”) |
| Batch API (od 22.12.2026, D23) | kroki `translate`, `occupation`, `localize` wysyłają zapytania paczką Batch (ten sam klucz, połowa ceny, wynik po kilku minutach – job czeka). Wyłączenie: `ai_budget.use_batch = false` w bazie |
| Limit wydatków (D23) | 50 zł/mies. z VAT, w tabeli `ai_budget` (edytowalne). Każdy krok zapisuje koszt w `ai_usage`; ponad dzienną pulę oferty czekają do jutra. Dodatkowo w console.anthropic.com → Limits ustaw miesięczny limit ok. 10 $ (≈ 50 zł z VAT) jako drugi bezpiecznik |

## 7c. Test modeli AI – model lokalny (Ollama) i inne API (od 21.12.2026)

| Co | Wartość |
|---|---|
| Po co | ta sama ocena doświadczenia ofert różnymi modelami, porównanie jakości i kosztu (`python -m app judge`, `judge-compare`, tabela `model_verdicts`); test tłumaczeń: `tr-export` (Actions), `tr-run` (komputer), `tr-compare` – nic nie zapisuje w bazie |
| Model lokalny | Ollama (https://ollama.com, darmowe, bez konta) na komputerze właściciela (Radeon RX 7900 XT 20 GB); instrukcja: `engine/LOCAL_MODEL.md` |
| Zmienne (tylko lokalnie w `engine/.env`, nigdy w repo) | `DATABASE_URL` (ten sam co w Actions), `JUDGE_BASE_URL` (domyślnie `http://localhost:11434/v1`), `JUDGE_MODEL` (np. nazwa modelu z Ollama), opcjonalnie `JUDGE_API_KEY` (tylko dla płatnych API innych firm – na razie żadnego) |
| Koszt | lokalnie: tylko prąd (ok. 0,4 kWh na godzinę pracy karty); Haiku w Actions: krok `judge-haiku`, limit 2,5 mln tokenów wejścia (ok. 0,25 $) |

## 7b. Dane płacowe do szacunków (bez kont)

| Źródło | Dostęp |
|---|---|
| BFS (CH), SSB (NO), SCB (SE), CBS (NL) | publiczne API PxWeb/OData bez klucza; dane wpisane migracją (`wage_estimates`), nie pobierane na żywo |
| Entgeltatlas BA (DE) | `rest.arbeitsagentur.de/infosysbub/entgeltatlas`, publiczny klucz strony Entgeltatlas w nagłówku `X-API-Key` (nie sekret, nigdzie nie zapisany); jednorazowy odczyt 19.12.2026 za zgodą właściciela |

## 8. Panel właściciela

| Co | Wartość |
|---|---|
| Logowanie zespołu | **https://getbetterjob.eu/zespol** – sam PIN (dla subskrybentów niewidoczne) |
| Ustawienie PIN-u | raz: zaloguj się mailem na /login (konto właściciela) → Ustawienia → Ustaw PIN |

---

## Do zrobienia

- [x] Stripe: Customer portal zapisany.
- [x] Stripe: webhook na `https://getbetterjob.eu/api/stripe/webhook`.
- [x] Stripe: Public details → Website i regulamin na `getbetterjob.eu`.
- [x] Regulamin + polityka prywatności (`/regulamin`, `/polityka-prywatnosci`), zgoda na regulamin w Stripe Checkout.
- [ ] Regulamin: dane sprzedawcy. Prawo konsumenckie wymaga imienia i nazwiska (albo firmy) oraz adresu – wpisać w Vercelu `SELLER_NAME` / `SELLER_ADDRESS` (można adres wirtualnego biura). Przed kampaniami – przegląd przez prawnika.
- [ ] Anthropic: założyć konto API, kupić kredyt, utworzyć klucz i wpisać go w GitHub → Settings → Secrets → Actions jako `ANTHROPIC_API_KEY` (tłumaczenie tytułów).
- [ ] Resend: usunąć nieużywany pierwszy klucz API.
- [ ] Supabase: Authentication → Sign In / Providers → Email → włączyć „Prevent use of leaked passwords” (jeśli dostępne w planie).
- [ ] OVH: zwrot pieniędzy za nieudane zamówienia (jeśli pobrali).
- [x] Poczta kontaktowa `kontakt@getbetterjob.eu` – odbiór przez ImprovMX.
- [x] Gmail „Wyślij jako” kontakt@getbetterjob.eu (przez Resend SMTP), nadawca „GetBetterJob”.
- [x] Stripe: potwierdzenia udanych płatności i zwrotów włączone.
- [x] Test zakupu kuponem 100% (zakup bez logowania → automatyczne odblokowanie) – działa.
- [x] Testowa subskrypcja TEST101 anulowana (webhook na nowej domenie działa).

- Bundesagentur Jobsuche API (rest.arbeitsagentur.de): bez konta, publiczny klucz z dokumentacji API (nie jest sekretem). Źródło `bundesagentur_jobsuche`.
- Adzuna API (developer.adzuna.com): konto deweloperskie (okres próbny tylko do oceny danych, bez publikacji). Sekrety Actions `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`. Krok `adzuna-probe` w daily.yml = raport bez zapisu. Wniosek partnerski wysłany 20.12.2026 (kontakt@).
