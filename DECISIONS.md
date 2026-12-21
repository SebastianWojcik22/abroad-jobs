# Decyzje projektowe

Każda decyzja: co, dlaczego, kiedy do niej wrócić. Najnowsze na górze.

## 2026-11-27 – Faza 0

### D1. Stos: Python (silnik) + Next.js (panel) – zgodnie z promptem
Oba istniejące repo (`iceland-jobs`, `jobhunter3`) są w TypeScripcie, więc rozważałem jeden język dla całości. Zostaję przy Pythonie dla silnika, bo:
- z istniejącego kodu da się przenieść głównie **logikę** (wzorce regex, prompty, pomysły na scoring), a nie infrastrukturę. Scrapery Playwright z Islandii i tak wymagają przepisania na nowy interfejs,
- pydantic + httpx + tenacity dobrze pasują do ETL i ustrukturyzowanego wyjścia z LLM,
- silnik działa w GitHub Actions, a panel na Vercelu, więc niezależne języki niczego nie komplikują.

**Wrócić, jeśli:** utrzymanie dwóch języków zacznie realnie spowalniać pracę.

### D2. Przejmuję istniejący schemat Supabase jako migrację bazową
Projekt `abroad-jobs` (eu-central-1) miał 13 tabel zgodnych z promptem i dane startowe (marka PL, progi, 5 źródeł), ale bez historii migracji. Zapisałem go 1:1 jako `20261127170000_baseline.sql` i na produkcji oznaczyłem jako zastosowany. Nic nie zostało usunięte.

### D3. Dostęp do danych przez allowlistę `app_users` + role (owner/editor/viewer)
Pierwotne polityki RLS dawały **każdemu zalogowanemu** odczyt całej bazy. Magic link domyślnie pozwala się zarejestrować każdemu, więc każdy mógł czytać dane. Do tego `anon` czytał wszystkie zatwierdzone oferty z tłumaczeniami, czyli płatną treść za darmo.
Teraz: `is_staff()` daje odczyt, `can_edit()` (owner/editor) daje zapis, `raw_jobs`/`ingest_runs`/`fx_rates` zapisuje tylko silnik (service role). Publiczne zajawki ofert dodamy w Fazie 4 jako osobny widok z ograniczonymi kolumnami.
Migracja `20261127210000_roles_settings.sql` jest **już zastosowana na produkcji** (przetestowana lokalnie, a w CI testuje ją `supabase/tests/rls_test.sql`).

### D4. Ustawienia edytowalne z telefonu siedzą w bazie, nie w plikach
`country_settings` (waluta, założone godziny/tydz. z opisem założenia), `brand_pay_thresholds` (progi per marka i kraj), `content_templates` (szablony per marka). Panel edytuje je przez RLS, bez deployu.

### D5. Kursy walut: NBP tabela A, przechowywane jako „PLN za 1 jednostkę”
Przeliczenie na inną walutę docelową (np. RON dla przyszłej marki) liczę krzyżowo: `rate(X)/rate(target)`. Gdy pojawi się marka spoza PLN, dodamy ECB jako drugie źródło (`fx_rates.source`).

### D6. Prezentacja kwot
Miesięcznie zaokrąglam do 100 zł, godzinowo do 1 zł. Zawsze piszę „ok.”, typ (brutto / netto / „brutto/netto nieznane”) i kwotę oryginalną. Godziny tygodniowo per kraj są **założeniem** zapisanym w `country_settings.hours_assumption_note`. Miesiąc = 52/12 tygodnia.

### D7. Migracje: Supabase CLI (`supabase db push`) w GitHub Actions
Po merge do `main` workflow `deploy-db.yml` robi dump schematu i danych (artefakt trzymany 30 dni), a potem `db push`. Vercel wdraża frontend równolegle, więc zmiany schematu muszą być **wstecznie zgodne** (najpierw dodaj kolumnę, potem używaj jej w kodzie).

### D8. Harmonogram w GitHub Actions, nie w Vercel Cron
Silnik jest w Pythonie. Actions daje logi, ręczne uruchomienie z telefonu (aplikacja GitHub → Run workflow) i sekrety. Panel w Fazie 1 dostanie przycisk wywołujący `workflow_dispatch` przez GitHub API.

### D9. Logowanie: magic link (Supabase Auth), PKCE przez `/auth/callback`
Passkey jako opcja do rozważenia później. Konto spoza allowlisty po zalogowaniu widzi ekran „Brak dostępu” i zero danych.

### D10. PWA bez cache danych
Service worker istnieje tylko po to, żeby panel dało się zainstalować. Nie cache'uje odpowiedzi, bo stare dane w panelu do zatwierdzania byłyby gorsze niż brak trybu offline.

---

## 2026-12-11 – Kontrola ofert

### D11. Zatwierdzamy tylko oferty ze stawką z ogłoszenia; kontrola automatyczna co rano i przegląd losowy co noc
- `python -m app review` (po imporcie w `daily.yml`): oferta czekająca bez błędów → zatwierdzona; zatwierdzona z błędem → z powrotem do sprawdzenia. Kontrole: brak stawki, kwota nie występuje w tekście, tytuł mówi co innego niż opis, stawka nierealna, podejrzanie wysoka (`brand_pay_thresholds.monthly_pln_max`, edytowalne w Ustawieniach), poniżej minimum branżowego.
- Decyzja człowieka w panelu (`jobs.review_manual`) ma pierwszeństwo przed automatem. Panel nie pozwala zatwierdzić oferty bez stawki.
- `python -m app spotcheck` (`przeglad.yml`, co noc): 30 losowych zatwierdzonych ofert otwieramy u źródła (grzecznie, z robots.txt). 404/410 → wygasła; stawki nie ma na stronie → do sprawdzenia. Wyniki w `review_runs`, widoczne na górze listy ofert.
- Przy stawce pokazujemy dosłowne zdanie z ogłoszenia (`facts.salary_quote`, bez kontaktów). Minimum branżowe jest tylko dodatkiem z opisem „z przepisów, nie z ogłoszenia”, nigdy zamiast stawki.

### D12. Polskie tytuły: `jobs.title_tr` zamiast `job_translations`; obcy tytuł bez tłumaczenia nie jest zatwierdzany
- Tłumaczenie zależy od języka, nie od marki, więc trzymamy je w `jobs.title_tr` (`{"pl", "src", "by", "at"}`). `src` = tytuł źródłowy: zmiana tytułu u źródła unieważnia tłumaczenie. Tabela `job_translations` zostaje na pełne teksty marek.
- Język tytułu rozpoznajemy bez LLM (`app/lang.py`: słowa funkcyjne opisu + lista obcych nazw stanowisk). Tłumaczy `python -m app translate` (Claude, tylko tytuł, nic nie dopisuje). Kontrola dodaje błąd `no_pl_title`, więc klient nie zobaczy obcego tytułu.

### D13. Opis oferty w języku strony + warstwa kontroli przed publikacją
- Klient widział zdanie z ogłoszenia, z którego wzięliśmy stawkę. Często było w obcym języku i bez kontekstu. Teraz karta pokazuje opis w języku strony: tytuł, „W skrócie” (1–2 zdania) i sekcje w punktach według szablonu: zadania, wymagania, co oferuje pracodawca, ważne informacje. Opis firmy, ogólniki, RODO, dane osób i kontakty są usuwane. Zapis: `jobs.content_tr` = `{"src", "<język>": {"title", "summary", "sections", "check"}}`. Każda kolejna wersja językowa strony to nowy klucz.
- Kontrola przed publikacją (`python -m app localize`, Claude):
  1. szkic;
  2. kontrola w kodzie: szablon, język, brak kontaktów, każda liczba z opisu musi stać w ogłoszeniu;
  3. niezależny kontroler (osobne zapytanie) porównuje opis i naszą stawkę (kwota, waluta, okres, brutto/netto) ze źródłem;
  4. uwagi z 2. i 3. wracają do szkicu, najwyżej 2 podejścia.
- Kontrola ofert (`app review`):
  - nowa oferta zostaje zatwierdzona tylko z opisem, który przeszedł (`no_pl_content`);
  - opis, który nie przeszedł, cofa ofertę do przejrzenia (`pl_content_failed`); uwagi kontrolera widać w panelu;
  - zatwierdzonych ofert sam brak opisu nie cofa, bo opis dojdzie w nocy.
- Zmiana tytułu, opisu albo pola stawki przy imporcie czyści opis, a `src` pilnuje reszty. Przeliczenie stawki na zł zostaje w kodzie (kursy NBP), bez LLM.
- Zdanie ze stawką (`facts.salary_quote`) zostaje w silniku i panelu jako dowód dla kontroli. Klient go nie widzi.
- Koszt: wynik przebiegu zawiera licznik tokenów (`usage`). Pełne porównanie ze źródłem to ok. 2 zapytania na ofertę.

### D14. Model Claude: Haiku 5.5 zamiast Sonnet 5.5 (koszt)
- Opis z kontrolą na Sonnet 5.5 kosztowałby ok. 60 $/mies.; właściciel uznał to za za drogo. Haiku 5.5 jest ok. 20× tańszy: ok. 1–3 $/mies. przy ~100 nowych ofertach dziennie.
- Najgroźniejsze błędy (zmieniona kwota/godziny, kontakty, język, szablon) łapią kontrole w kodzie, niezależne od modelu. Słabszy model częściej obleje kontrolę – wtedy oferta czeka w panelu, nic błędnego nie trafia na stronę.
- Haiku nie ma serwerowego fallbacku przy odmowie: odmowa = brak opisu w tym przebiegu, następny spróbuje znowu.
- Batch API (−50%) odłożone: oszczędność ok. 1–2 $/mies., a wymaga zlecenia w kilku etapach rozłożonych na godziny.
- Przed pełnym uruchomieniem: krok „localize-test” (20 ofert) i przegląd wyników.

### D15. Twarde warunki publikacji (automatycznej) – pełna lista w `PROCES_OFERT.md`
- Publikacja zostaje automatyczna, ale tylko gdy oferta spełnia wszystkie warunki. Inaczej czeka w panelu z powodem.
- Nowe warunki po skanie bazy (12.2026):
  - tytuł widoczny dla klienta: nazwa stanowiska, nie hasło lub pytanie (`title_not_job`);
  - bez obcych słów (`title_foreign`);
  - bez WIELKICH LITER, stawki, (m/k), najwyżej 80 znaków (`title_style`, nie cofa zatwierdzonych);
  - waluta kraju albo EUR (`currency_odd`);
  - przeliczenie na zł (`no_pln`);
  - widełki ≤ 2,5× (`range_wide`);
  - link (`no_link`);
  - termin (`expired`);
  - duplikaty (`duplicate`: zostaje jedna, preferowana zatwierdzona).
- Opis po polsku: kod odrzuca obce słowa (obcy termin dozwolony tylko w nawiasie po polskim). Tytuł z opisu, który przeszedł kontrolę, staje się tytułem na stronie (`title_tr`), także dla polskich ogłoszeń agencji.
- Testy absurdalnych przypadków: `engine/tests/test_absurd.py`.
- Opis, który już przeszedł, jest weryfikowany ponownie:
  - kontrola w kodzie codziennie przy kontroli ofert;
  - kontroler AI na 100 opisach dziennie (`localize --recheck 100`), od najdawniej sprawdzonych.
  Opis, który nie przeszedł, dostaje nową próbę z uwagami, łącznie 3 próby.
- Właściciel (12.2026): na stronie tylko oferty po pełnej kontroli.
  - Opis przechodzi kod i **dwie** niezależne kontrole AI (druga z osobnym poleceniem).
  - `SOFT_FAILS` jest puste, więc oferta bez sprawdzonego opisu albo z tytułem do poprawy schodzi ze strony.
  - Zapytania idą równolegle (4 naraz).

### D16. Oferty bez stawki: oficjalne minimum branżowe, wyraźnie oznaczone (12.2026)
- W wielu krajach (Szwajcaria, Skandynawia) ogłoszenia nie podają stawki: płaca wynika z ustawy albo umowy zbiorowej, a kwotę ustala się z pracodawcą. Zasada „bez stawki nie publikujemy” odcinała tysiące ofert.
- Decyzja właściciela: taka oferta trafia na stronę, gdy dla jej kraju i branży jest oficjalne minimum w `sector_min_wages` (z linkiem do źródła). Karta mówi wprost: „Stawka nie podana w ogłoszeniu”, „min. …”, minimum w branży w tym kraju, do ustalenia z pracodawcą.
- Bez tokenów na dopasowanie: branżę nadaje kod (`app.classify`), minimum to złączenie z tabelą. Kontrole AI opisu dostają branżę i zgłaszają `category:`, gdy nie pasuje, oraz `salary:`, gdy ogłoszenie jednak podaje kwotę.
- **Wrócić, jeśli:** klienci mylą minimum ze stawką albo branże są często błędnie przypisane.

### D17. Szacunek stawki z oficjalnej statystyki płac i minima kantonalne (12.2026)
- Właściciel chce jak najwięcej ofert ze Szwajcarii z przewidywaną stawką tam, gdzie ogłoszenie jej nie podaje.
- **Minima kantonalne** (GE, BS, NE, JU, TI) w `sector_min_wages.region`. Kanton ustala kod z miasta (wykaz gmin BFS). Minimum kantonu ma pierwszeństwo przed krajowym, a branże z ogólnokrajową umową zbiorową zostają przy umowie.
- **Szacunek**: tabela `wage_estimates` (BFS LSE 2024, grupy zawodów CH-ISCO-19, duży region BFS rozpisany na kantony). Od 14.12 także Norwegia (SSB 2025, tabela 11418, STYRK-08, 2 cyfry) i Szwecja (SCB 2025, AM0110B, SSYK 2012, 3 cyfry – SCB nie podaje centyli dla 2 cyfr), cały kraj, pełny etat; źródło do dopisku w kolumnie `source_label`. Na karcie: „Stawka nie podana w ogłoszeniu”, „zwykle X–Y” (25. centyl – mediana) i dopisek, że to szacunek urzędu statystycznego, do ustalenia z pracodawcą.
- **Holandia i Niemcy (12.2026)**: NL – CBS 86355NED (2025), stawka godzinowa, grupy BRC 2014 (3 cyfry). DE – Entgeltatlas Bundesagentur für Arbeit (2025, pełny etat), grupy KldB 2010 (3 cyfry) × poziom wymagań (Helfer, Fachkraft, Spezialist, Experte), kod „513-1”; dane pobrane za zgodą właściciela (19.12). W obu krajach bez grup, w których 25. centyl jest niższy od ustawowej płacy minimalnej (dane obejmują młodocianych/staże). **Irlandia** pominięta: CSO podaje dla zawodów tylko medianę dla 9 szerokich grup, bez 25. centyla.
- **Dania i Kanada (20.12.2026, „Tak” właściciela na szacunki dla nowych krajów)**: DK – Danmarks Statistik LONS20 (2025), DISCO-08 3 cyfry, dolny kwartyl i mediana zarobków na godzinę (z emeryturą i urlopem, opisane w źródle). CA – Job Bank wages open data 2026 (LFS 2024–2025), NOC 2021, krajowe Q1 i mediana, tylko stawki godzinowe. Kolejne: AT, BE, IE, AU, NZ.
- Kolejność przy ofercie bez stawki: oficjalne minimum (ustawa, umowa) → szacunek → brak (oferta czeka).
- **Grupa zawodu**: Claude wybiera ją z zamkniętej listy, nigdy kwoty. Dwie niezależne klasyfikacje muszą się zgodzić (`app.occupation`), a kontrola opisu może grupę odrzucić (`occupation:`). Do sortowania i filtra płacy liczy się dolna granica (25. centyl).
- **Wrócić, jeśli:** klienci traktują szacunek jak obietnicę płacy albo kontrola często odrzuca grupy zawodów.

### D18. Poziom prostych prac: „Bez doświadczenia” albo „Z doświadczeniem” (14.12.2026)
- Decyzja właściciela: oferta jest z doświadczeniem albo bez. Etykieta „Z przyuczeniem” znika.
- „Z doświadczeniem” (`some`): ogłoszenie albo polskie wymagania po kontroli AI żądają doświadczenia jako warunku (np. 2–3 lata). „Mile widziane” się nie liczy.
- „Bez doświadczenia” (`none`): reszta. Uprawnienia (prawo jazdy, karta wózkowa, VCA) to nie doświadczenie; są w wymaganiach na karcie.
- Od 5 lat wymaganego doświadczenia albo przy nazwanym zawodzie: „Dla fachowców” (bez zmian).

### D19. Prace specjalistyczne: tylko tytuł i wymagania zamiast pełnego opisu (17.12.2026)
- Decyzja właściciela („na razie”): oferty „Dla fachowców” (`segment = pro`) dostają od AI tylko polski tytuł i sekcję „Wymagania”. Bez „W skrócie”, zadań, warunków i ważnych informacji. Stawka, zakwaterowanie i miejsce są na karcie z naszych pól.
- Proste prace (`segment = basic`, z doświadczeniem i bez) dostają pełny opis jak dotąd.
- Kontrola bez zmian: kod (tytuł, język, liczby tylko z ogłoszenia, brak kontaktów) + dwie niezależne kontrole AI. Kontroler wie, że to same wymagania, więc nie zgłasza braku innych sekcji, ale zgłasza pominięte ważne wymaganie (`requirements:`) i zły odczyt stawki (`salary:`).
- Kolejność w nocnym przebiegu: najpierw proste prace, potem specjalistyczne.
- Pełne opisy prac specjalistycznych, które już przeszły kontrolę, zostają. Pełny opis, który nie przeszedł, powstaje od nowa już tylko z wymaganiami. Prosta praca z samymi wymaganiami (zmiana segmentu) dostaje pełny opis.
- **Wrócić, jeśli:** właściciel zechce pełnych opisów dla fachowców (zmiana `REQ_ONLY_SEGMENTS` w `engine/app/localize.py`).

### D20. Kraj pracy z ogłoszenia i niska stawka do ręcznej oceny (19.12.2026)
- Zgłoszenie właściciela: oferta „konsultant wsparcia klienta, Norwegia, 6 000 zł”, a praca jest na Cyprze (NAV publikuje też oferty z pracą za granicą).
- Kraj pracy bierzemy z ogłoszenia (NAV: `workLocations.country`). Kraj spoza obsługiwanych (`country_settings.is_enabled`) nie trafia na stronę (`country_unsupported`). Tytuł, który wskazuje inny kraj niż oferta, też nie (`country_mismatch`).
- Niska stawka: decyzja właściciela – „nie odrzucajmy od razu, oznaczajmy do ręcznej weryfikacji”, bo oferta może mieć inne zalety. Próg = „min.” kraju w Ustawieniach (`brand_pay_thresholds.monthly_pln_min`, kraj albo `*`). Poniżej progu oferta czeka w „Do przejrzenia” (`pay_low`). Zatwierdzenie ręczne zostaje (automat nie zmienia statusów ręcznych).
- **Wrócić, jeśli:** właściciel ustali inną regułę (np. próg osobno dla netto i brutto albo wyjątki za zakwaterowanie).

### D21. AI tylko dla ofert zgodnych z celem strony (20.12.2026)
- Decyzja właściciela: pieniądze na AI wydajemy tylko na oferty dla zwykłej osoby bez doświadczenia albo z minimalnymi umiejętnościami. Specjalistyczne mogą być na stronie w zakładce „Specjalistyczne”, ale bez rozbudowanych opisów.
- Zakres AI (`localize.ai_scope`): pełny opis = prosta praca bez doświadczenia; same wymagania = prosta praca z doświadczeniem, specjalista w fachu (kategoria `trades`: sprzedawca, kierowca, kucharz, elektryk) albo specjalista z sygnałem prostej pracy w treści (`SIMPLE_SIGNS`: „bez doświadczenia”, „keine Erfahrung”, „Quereinsteiger”, „sesong”, „Helfer”, „packhouse”…); pozostali specjaliści (lekarz, pielęgniarka, inżynier, kierownik, IT, biuro) – bez opisu i bez szacunku płacy (`occupation`), karta z naszych pól. Nic nie jest usuwane.
- Symulacja na 7 dniach (5 183 oferty): pełny opis 1 072, same wymagania 1 723, bez AI 2 388. Próbka 80 ofert „bez AI”: same zawody specjalistyczne i kierownicze. Koszt opisów i szacunków niższy o ok. 45%.
- Powrót: `AI_SCOPE = False` w `app/localize.py`.

### D22. Teksty strony: prawdziwa skala, bez liczb na niekorzyść (20.12.2026)
- Hero pod osobę bez doświadczenia. Nagłówek z kwotą tylko dla prawdziwej oferty: bez doświadczenia, mieszkanie w cenie, kwota brutto/netto od `HERO_PAY_MIN` (18 000 zł/mies., `web/src/app/(site)/pl/page.tsx`). Inaczej wersja bez kwoty.
- Pokazujemy: „ponad 5 000 pracodawców” (wszyscy, od których zbieramy, `public_collect_stats`), „ponad 900 sprawdzonych ofert tygodniowo” (zatwierdzone w 7 dni), liczbę ofert bez doświadczenia. Zawsze zaokrąglone w dół. Nie pokazujemy liczby krajów, ofert „w bazie”, łącznej liczby ani specjalistycznych.
- Źródła: „kilkadziesiąt źródeł” (dziś 57 aktywnych). „200+” dopiero, gdy będzie prawdą.

### D23. Weryfikacja doświadczenia: trzech sędziów, AI raz na ofertę, Batch, limit 50 zł (21.12.2026)
Decyzje właściciela z 21.12.2026 (wieczór), po teście 3 modeli na 400 ofertach.
- **Dlaczego**: same reguły (regex) dawały pętlę „poprawka → nowy błąd”. Test pokazał błędy w obie strony: na stronie „bez doświadczenia” ok. 1–2% ofert wymaga doświadczenia, a ok. 13–18% ofert „z doświadczeniem” go nie wymaga (np. „doświadczenie mile widziane”) i niepotrzebnie się chowa.
- **Trzech sędziów, decyduje większość**: (1) regex na oryginale ogłoszenia (0 zł), (2) sprawdzony polski opis (powstaje i tak dla prostych prac), (3) AI-sędzia czytający **oryginał** i podający dosłowny cytat; kod sprawdza, że cytat stoi w ogłoszeniu, inaczej werdykt „wymagane” się nie liczy. Błąd tłumaczenia nie zmienia etykiety, bo dwa głosy opierają się na oryginale.
- **Oba kierunki**: AI ocenia wszystkie proste oferty (none i some), nie tylko „bez doświadczenia”. Gdy głosy się nie zgadzają i brak większości – bezpieczna etykieta „Z doświadczeniem” (oferta zostaje, nic nie zdejmujemy) i wpis na listę rozbieżności; z niej powstają nowe reguły z testem regresji.
- **Raz na ofertę**: AI-sędzia ocenia ofertę jeden raz, po pobraniu, tylko gdy nie ma twardego błędu (brak stawki, duplikat, wygasła). Ponownie tylko przy zmianie treści ogłoszenia.
- **Model**: Haiku (automatycznie w Actions, bez komputera właściciela). Lokalny Qwen (najlepszy w teście, darmowy, wymaga włączonego komputera) – możliwy później jako zamiennik albo drugi sędzia sporów.
- **Opisy** zostają na Haiku (lokalne modele myliły więcej słów).
- **Batch API** (−50%, ta sama jakość, wynik po kilku godzinach) dla wszystkich wywołań Haiku: opisy, kontrole opisów, tytuły, AI-sędzia.
- **Limit**: 50 zł miesięcznie na Claude API (złotówki). Po przekroczeniu kroki AI się zatrzymują (oferty czekają), darmowe kroki działają dalej.
- **Kontrola jakości**: cotygodniowa losowa próbka ze strony; cel < 1% błędów, każdy znaleziony błąd = reguła + test (zasada z PROCES_OFERT.md).
- **Zmiany etykiet na stronie** po pierwszym przeglądzie całej bazy – dopiero po raporcie i „Tak” właściciela.

## Audyt istniejących repo (co bierzemy, co przepisujemy)

### `SebastianWojcik22/iceland-jobs` (Next.js 16 + Supabase + OpenAI + Playwright)
| Element | Decyzja |
|---|---|
| 5 providerów IS (alfred.is, EURES, island.is, jobs.is, storf.is) – `src/providers/*` | **Przepisać** na nowy interfejs `Source.fetch() -> list[RawJob]` (Faza 1). Uwaga: alfred/island/jobs.is/storf to scraping Playwright z heurystycznymi selektorami. Przed przeniesieniem trzeba sprawdzić regulamin i `robots.txt` każdego portalu. EURES używał wewnętrznego endpointu wyszukiwarki (`/api/jv-search/search`) z podszytym User-Agentem przeglądarki, czego **nie przenoszę**. Szukam oficjalnego dostępu do danych EURES. |
| `housing-detector.ts`, `pair-detector.ts`, sygnały w `job-scorer.ts` | **Przenieść logikę** (wzorce regex EN/IS) do scoringu jakości. Oszczędzają wywołania LLM. |
| Prompt tłumaczenia `lib/openai/translator.ts` | **Wzorzec** dla promptu Claude (Faza 2): pola `requirements`, `languageNote`, flaga „wymagany lokalny ID” (kennitala), którą warto uogólnić na każdy kraj. |
| `discovery/` (Google Places → crawl www → ranking maili) | **Przenieść w Fazie 3** do wzbogacania katalogu pracodawców (www, strona karier, typ ATS). Ranking maili przydaje się do CRM (tylko firmowe adresy, RODO). |
| Outreach przez Gmail API (masowa kampania, crony wysyłki) | **Nie przenoszę.** Prompt wymaga wyłączonej masowej wysyłki i ręcznego zatwierdzania każdego maila. |
| Panel (tabele desktopowe) | **Przepisany** od zera jako mobile-first. Przejęty wzorzec klientów `@supabase/ssr` i `proxy.ts`. |
| Migracje SQL | Nie przenoszę. Model danych jest inny (jeden kraj, osoba szukająca pracy). |

### `SebastianWojcik22/jobhunter3` (TS, CLI + Telegram, dopasowanie CV)
| Element | Decyzja |
|---|---|
| Scrapery pracuj.pl, LinkedIn itd. | **Nie.** Polski rynek IT nie jest naszym celem, a LinkedIn jest wykluczony z założeń. |
| Deduplikacja SHA-256, retry, rate limiter | Pomysły już są w nowym kodzie (`RawJob.content_hash`, tenacity). |
| Zasada „anti-hallucination” (pełny opis w prompcie, model nie zgaduje) | **Przyjęta** jako reguła promptów (sekcja 7 briefu). |
| Bot Telegram | Możliwy przyszły kanał powiadomień (raport dzienny, błędy źródeł). Na razie nie. |
