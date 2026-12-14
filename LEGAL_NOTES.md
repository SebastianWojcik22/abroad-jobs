# Notatki prawne – do sprawdzenia z prawnikiem

> Szkic przygotowany przez Claude. To lista pytań, a nie porada prawna.

## Model biznesowy
- [ ] Potwierdzić, że płatna subskrypcja z ofertami i poradnikami to **usługa informacyjna**, a nie pośrednictwo pracy (ustawa o rynku pracy i służbach zatrudnienia z 2025 r. oraz wymóg wpisu do KRAZ).
- [ ] Zakaz pobierania opłat od kandydata za znalezienie pracy: czy abonament na dostęp do informacji jest bezpieczny i jak to sformułować w regulaminie.
- [ ] Przyszły model prowizyjny B2B (agencja płaci za kandydata): co wymaga KRAZ i jakie umowy z agencjami. Moduł będzie za flagą i włączony dopiero po konsultacji.

## Regulamin i komunikacja
- [ ] Regulamin subskrypcji (Herohero / Stripe): prawo odstąpienia, treści cyfrowe, reklamacje.
- [ ] Zastrzeżenia: nie gwarantujemy zatrudnienia, oferty pochodzą od podmiotów trzecich, kwoty w PLN są szacunkowe (kurs NBP z dnia X), brutto ≠ netto.
- [ ] Oznaczanie treści sponsorowanych, jeśli agencje będą płacić za wyróżnienie.
- [ ] Rolki z „około X zł”: czy to wystarcza, żeby nie wprowadzać w błąd (nieuczciwe praktyki rynkowe). U nas liczba zawsze pochodzi z konkretnej oferty.

## Źródła danych i licencje
- [x] **Adzuna (sprawdzone 2026-11-29)**: [warunki API](https://developer.adzuna.com/docs/terms_of_service). Użycie komercyjne / w usłudze generującej przychód wymaga umowy licencyjnej; darmowy i płatne plany tylko „personal and academic”; zakaz kontaktowania się z dostawcami ofert; obowiązkowe logo „Adzuna” z linkiem. **Decyzja: nie używamy bez licencji.**
- [ ] Przejrzeć tabelę w `sources/README.md`: licencje, wymagane atrybucje, czy dozwolone jest użycie komercyjne i **odsprzedaż w płatnej subskrypcji** (szczególnie Adzuna, NAV, Työmarkkinatori, EURES).
- [ ] Prawo do baz danych (sui generis) przy scrapingu portali bez API.
- [ ] Tłumaczenie ofert: czy publikacja przetłumaczonego opisu narusza prawa autorskie wydawcy ogłoszenia (rozważyć własne streszczenie + link do oryginału).

## RODO
- [ ] Nie zapisujemy danych osobowych rekruterów z ogłoszeń (wyjątek: jedyny kanał aplikowania, a i wtedy tylko to, co było publicznie w ogłoszeniu).
- [ ] CRM: dane kontaktowe agencji z KRAZ (publiczny rejestr), podstawa przetwarzania (uzasadniony interes), obowiązek informacyjny przy pierwszym kontakcie.
- [ ] Telefoniczny kontakt B2B: zgody marketingowe według prawa komunikacji elektronicznej (PKE).
- [ ] Masowe maile: **wyłączone**. Ustalić, kiedy i na jakiej podstawie można wysyłać (PKE, zgoda na komunikację elektroniczną).
- [ ] Subskrybenci: polityka prywatności, podmioty przetwarzające (Supabase, Vercel, Anthropic, Herohero/Stripe), transfery poza EOG.
- [ ] **OpenStreetMap (katalog pracodawców, np. hotele w CH)**: licencja ODbL 1.0. Wymagane oznaczenie „© OpenStreetMap contributors”. Bierzemy tylko dane firmowe (nazwa, www, telefon firmy, e-mail ogólny – imienne odrzucamy). Gdyby baza kontaktów była udostępniana publicznie (np. subskrybentom jako lista), to jako baza pochodna podlega share-alike (udostępnienie na ODbL). Do CRM na własny użytek – bez ograniczeń.
- [ ] **Le Forem / ODWB (Belgia, źródło `forem_be`)** – **WYŁĄCZONE od 2026-12-14**: robots.txt odwb.be (i leforem-digitalwallonia.opendatasoft.com) ma `User-agent: *` / `Disallow: /api/`, więc API eksportu jest dla botów zamknięte mimo otwartej licencji. Nie obchodzimy. Włączamy dopiero po pisemnej zgodzie Le Forem/ODWB albo zmianie robots.txt. Dotychczasowe ustalenia: licencja **CC BY-SA 4.0** ([zbiór](https://www.odwb.be/explore/dataset/offres-d-emploi-forem/)). Użycie komercyjne dozwolone. Wymagane oznaczenie „Źródło: Le Forem, CC BY-SA 4.0” (jest w opisie każdej oferty i w panelu). **Share-alike**: treści pochodne z tych danych udostępniane publicznie (np. opis oferty, tłumaczenie, zestawienie ofert) muszą być na tej samej licencji – przy publikacji zaznaczyć licencję; nie łączyć z treściami, których nie możemy tak udostępnić. Do potwierdzenia z prawnikiem: czy zamknięcie danych za paywallem nie koliduje z CC BY-SA (licencja nie zabrania pobierania opłat, ale nie wolno dodawać ograniczeń technicznych/prawnych dla odbiorcy co do dalszego udostępniania tych treści). Nazwy pracodawców będące imieniem i nazwiskiem osoby fizycznej usuwamy.
- [ ] **Szwajcaria**: leasing pracowników z zagranicy do CH jest zakazany (AVG). Oferty „polska agencja pracy tymczasowej → Szwajcaria” traktujemy jako ryzykowne. Patrz `sources/SZWAJCARIA.md`.
