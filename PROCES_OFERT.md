# Droga oferty: od pobrania do strony

Wszystko dzieje się automatycznie, codziennie ok. 6:23 (GitHub Actions `daily.yml`) i w nocy ok. 2:17 (`przeglad.yml`).
Oferta, która nie spełni choć jednego warunku, **nie trafia na stronę**. Czeka w panelu w „Do przejrzenia” z powodem.
Nic nie jest kasowane.

## 1. Kursy walut (`app fx`)
Pobieramy kursy NBP (tabela A). Bez kursu nie da się pokazać stawki w złotówkach, więc oferta nie przejdzie (warunek `no_pln`).

## 2. Pobranie ofert (`app ingest`)
- Źródła: oficjalne API urzędów pracy (NAV, JobTech), systemy rekrutacyjne firm, polskie agencje. Nie pobieramy z LinkedIn, Indeed, Facebooka ani Instagrama.
- Każda oferta dostaje odczytaną stawkę (kwota, waluta, okres, brutto/netto) i przeliczenie na zł/mies. Przeliczenie robi kod według kursu NBP, nie AI.
- Ta sama oferta z kilku źródeł = jeden wpis.
- Gdy u źródła zmieni się tytuł, opis albo stawka, stary polski opis jest kasowany. Oferta przechodzi kontrolę od nowa.
- Nowa oferta ma status „do przejrzenia”.

- Jeśli przy ponownym pobraniu zmieni się tytuł, opis albo tekst stawki opublikowanej oferty (zatwierdzonej automatycznie), oferta wraca do „czeka” i znika ze strony do czasu ponownej kontroli.

## 3. Polski tytuł (`app translate`, Claude Haiku)
Obce tytuły są tłumaczone na nazwę stanowiska po polsku. Hasło albo pytanie zamieniamy na stanowisko.

## 4. Polski opis + 2 kontrole (`app localize`, Claude Haiku)
Opis dostają tylko oferty, które poza opisem spełniają już wszystkie warunki (pkt 5). Nie płacimy za opisy ofert bez stawki.
Opisy są zapisywane partiami po 100 ofert, więc przerwany przebieg (np. limit czasu) nie traci gotowych opisów. Gdy API przestaje odpowiadać, przebieg kończy się po bieżącej partii, a reszta czeka na następny.

1. **Szkic (AI).** AI przygotowuje:
   - tytuł, czyli nazwę stanowiska;
   - „W skrócie”;
   - punkty w sekcjach: zadania, wymagania, co oferuje pracodawca, ważne informacje.

   Opis firmy, ogólniki i dane osób są pomijane.

   **Prace specjalistyczne („Dla fachowców”, D19, od 17.12.2026):** AI przygotowuje tylko tytuł i sekcję „Wymagania” (bez „W skrócie” i innych sekcji). Kontrola w kodzie i obie kontrole AI działają tak samo; kontroler nie zgłasza braku innych sekcji, ale zgłasza pominięte ważne wymaganie. Nocny przebieg opisuje najpierw proste prace, potem specjalistyczne. **Od 20.12.2026 (D21):** pełny opis tylko proste prace bez doświadczenia; same wymagania: proste prace z doświadczeniem, specjaliści w fachu (`trades`) i specjaliści z sygnałem prostej pracy w treści; pozostali specjaliści bez opisu AI i bez szacunku płacy (kontrola nie wymaga dla nich opisu, specjalista bez stawki w ogłoszeniu nie trafia na stronę). Liczba pominiętych w logu kroku `localize`.
2. **Kontrola w kodzie** (sztywne reguły, bez AI):
   - tytuł:
     - jest nazwą stanowiska, a nie hasłem ani pytaniem;
     - nie ma wykrzyknika ani obcych słów;
     - nie ma WIELKICH LITER, stawki ani (m/k);
     - ma najwyżej 80 znaków;
   - „W skrócie” ma 20–220 znaków i nie zawiera kwot;
   - w każdej sekcji jest najwyżej 8 punktów, a każdy punkt ma najwyżej 200 znaków;
   - nie ma e-maili, telefonów, linków ani emoji;
   - tekst jest po polsku i nie zawiera obcych słów (obcy termin wolno zostawić tylko w nawiasie po polskim);
   - **każda liczba w opisie stoi w oryginale**, więc AI nie może zmienić stawki, godzin ani dopisać kwoty za zakwaterowanie.
3. **Dwie niezależne kontrole AI (osobne zapytania, druga nie widzi wyniku pierwszej).** Porównuje opis z oryginałem punkt po punkcie. Sprawdza:
   - czy nic nie dopisano;
   - czy niczemu nie zaprzeczono;
   - czy tytuł to stanowisko;
   - czy nie pominięto ważnych faktów;
   - czy nasza stawka zgadza się z ogłoszeniem (kwota, waluta, okres, brutto/netto).
4. Jeśli są błędy, uwagi wracają do szkicu. Są **najwyżej 2 podejścia**. Gdy dalej są błędy, opis jest oznaczony jako „nie przeszedł” i oferta nie trafia na stronę.
5. Opis, który nie przeszedł, dostaje w kolejnych dniach nową próbę z uwagami. Wyjątek: zła branża albo stawka w ogłoszeniu, której nasz system nie odczytał. Nowy opis tego nie naprawi, więc oferta od razu czeka na Twoją ocenę (wraca do kontroli, gdy zmieni się ogłoszenie). Łącznie jest **5 prób**, potem zostaje do Twojej oceny w panelu.
6. **Ponowna weryfikacja opisów, które już są na stronie:**
   - kontrola w kodzie (pkt 2) jest powtarzana **codziennie dla każdej oferty**;
   - niezależny kontroler AI sprawdza ponownie **100 opisów dziennie**, od najdawniej sprawdzonych, więc każdy opis wraca do kontroli co kilkanaście dni;
   - błąd oznacza, że oferta schodzi ze strony, a opis powstaje od nowa z uwagami.

Tytuł widoczny na stronie to tytuł z opisu, który przeszedł kontrolę.

## 5. Kontrola i publikacja (`app review`, bez AI)
Oferta trafia na stronę tylko wtedy, gdy **wszystkie** warunki są spełnione:

| # | Warunek | Kod w panelu |
|---|---|---|
| 1 | Stawka jest w ogłoszeniu **albo** jest oficjalne minimum dla kraju (lub kantonu) i branży (tabela „Minimalne stawki”, z linkiem do ustawy lub umowy zbiorowej) **albo** szacunek z oficjalnej statystyki płac dla zgodnie ustalonej grupy zawodu (tabela `wage_estimates`: CH – BFS, NO – SSB, SE – SCB, NL – CBS, DE – Entgeltatlas BA, DK – Danmarks Statistik, CA – Job Bank) | `no_salary` |
| 2 | Kwota stoi w tekście ogłoszenia | `amount_mismatch` |
| 3 | Stawka w tytule zgadza się z opisem | `title_vs_text` |
| 3a | Kwota stawki nie jest w ogłoszeniu tylko dietą albo dodatkiem (np. „25 € diety za dzień”, „20 000 kr dodatku rekrutacyjnego”) | `salary_is_benefit` |
| 4 | Kwota pasuje do okresu (np. nie 2600 €/h, nie 1 €/mies.); widełki od ≤ do | `implausible` |
| 5 | Widełki najwyżej 2,5× | `range_wide` |
| 6 | Nie powyżej progu „podejrzanie wysoko” dla kraju (Ustawienia) | `pay_too_high` |
| 6a | Nie poniżej progu „min.” dla kraju (Ustawienia). Taka oferta nie jest odrzucana, tylko czeka na Twoją ocenę w panelu (DECISIONS D20) | `pay_low` |
| 7 | Nie poniżej minimum w branży (dla kwot brutto) | `below_min_wage` |
| 8 | Waluta = waluta kraju albo EUR (np. nie PLN w Holandii) | `currency_odd` |
| 8a | Kraj pracy jest wśród obsługiwanych krajów (Ustawienia). NAV podaje kraj pracy w ogłoszeniu – oferta z pracą na Cyprze nie jest „Norwegią” | `country_unsupported` |
| 8b | Tytuł nie wskazuje innego kraju niż kraj oferty (np. „… \| Cyprus” przy Norwegii, „na Islandii” przy Norwegii) | `country_mismatch` |
| 8c | To nie praktyka, nauka zawodu (Lehrstelle, apprendistato), praca dyplomowa, służba cywilna (Zivildienst) ani oferta tylko dla osób z rentą IV; AI takich ofert nie opisuje | `not_adult_job` |
| 9 | Da się przeliczyć na złotówki | `no_pln` |
| 10 | Jest tytuł | `no_title` |
| 11 | Tytuł po polsku | `no_pl_title` |
| 12 | Tytuł to nazwa stanowiska, a nie hasło lub pytanie | `title_not_job` |
| 13 | Brak obcych słów w tytule | `title_foreign` |
| 14 | Tytuł bez WIELKICH LITER, stawki, (m/k), najwyżej 80 znaków | `title_style` |
| 15 | Jest link do ogłoszenia | `no_link` |
| 16 | Termin zgłoszeń nie minął | `expired` |
| 16a | Ogłoszenie nie jest starsze niż rok | `stale` |
| 16b | To nie praca tylko za prowizję ani „od drzwi do drzwi” (kwota w takim ogłoszeniu to możliwy zarobek, nie pensja) | `commission_pay` |
| 17 | To nie duplikat oferty, która już jest na stronie (ten sam tytuł bez „Kopia/Kopier –”, pracodawca, kraj i miasto) | `duplicate` |
| 18 | Jest polski opis… | `no_pl_content` |
| 19 | …który przeszedł obie kontrole z pkt 4 | `pl_content_failed` |
| 20 | Nocny przegląd nie zgłosił problemu (pkt 6) | `spot_salary_missing` |

- Oferta, która już jest na stronie, a przestała spełniać warunki, **wraca do przejrzenia**. Nie ma wyjątków: bez sprawdzonego opisu nie ma oferty na stronie (decyzja właściciela, 12.2026).
- Ofert ustawionych ręcznie w panelu automat nie zmienia.

## 5b. Sekcja i branża oferty (bez AI)
- Sekcję („Proste prace” / „Specjaliści”), poziom i branżę ustala kod (`engine/app/classify.py`, funkcje `classify_full` i `place`).
- **Najpierw polski tytuł**, potem oryginalny. Polskie nazwy są jednolite, więc obce tytuły nie trafiają do złych branż.
- Prosta praca po polskim tytule (sprzątacz, magazynier, pracownik produkcji, zmywacz, kasjer…) = „Proste prace”, nawet gdy ogłoszenie ma wymagania.
- Nazwany zawód (malarz, piekarz, szlifierz, kierowca autobusu, monter wind…) = „Specjaliści / Fachowcy”. „Pomocnik …” (np. „pomocnik rzeźnika”) zostaje w prostych pracach.
- Lekarz, nauczyciel, konsultant, prawnik, kierownik, koordynator zespołu… = „Specjaliści” z własną kategorią.
- **Poziom doświadczenia sprawdzany z polskimi wymaganiami** (po kontroli AI): gdy wymagania żądają doświadczenia albo uprawnień (nie jako „atut”, „mile widziane”, „przeszkolimy”), oferta nie jest „Bez doświadczenia”.
- **Nieprzetłumaczony tytuł** (pierwsze słowo polskiego tytułu przepisane z obcego oryginału, np. „Butikschef”, „Overlege w onkologii”) = `title_foreign`: oferta schodzi ze strony, a nocny opis tłumaczy tytuł od nowa.
- Ogólne „specjalista”/„HR” w obcym tytule nie robi z prostej pracy (zbieracz zamówień) ani z zawodu (tapeciarz) stanowiska biurowego.
- Doktoranci i naukowcy (PhD, doktorant, postdoc, researcher, badacz, forsker) oraz policjanci (policjant, funkcjonariusz policji, Polizist, politibetjent, politi-stasjon/-medarbeider) to zawsze „Dla fachowców” – wymagają dyplomu albo akademii policyjnej, nawet gdy opis nie mówi o doświadczeniu (audyt 20.12: 27 ofert miało „Bez doświadczenia”/„Z doświadczeniem”). Dyrektorzy (direktør, director, dyrektor), rektorzy i profesorzy oraz prawnicy to też „Dla fachowców” (20.12, z wątku contentu). Strażnik więzienny zostaje prostą pracą (szkolenie na miejscu).
- Zgłoszenie „na zapas” („Otwarta aplikacja”, „spontaniczna aplikacja”) to nie oferta pracy = `title_not_job`.
- Branża z polskiego tytułu: służby więzienne i policja = „inne”, leśnictwo = „rolnictwo i zbiory”, wentylacja = budowa; samo słowo „transport” w nazwie (np. „skrzynie transportowe”) nie robi z oferty transportu.
- Ogólne stanowisko („Pracownik …”, „Osoba …”, „Młodszy …”, „Recepcjonista”) z wymaganym prawem jazdy albo certyfikatem zostaje w prostych pracach; „Dla fachowców” tylko nazwany zawód. Fachowiec bez branży w tytule dostaje podkategorię „inne” (nie zgadujemy jej z obowiązków).
- Obróbka (CNC, frezer, tokarz, CAD/CAM) to fachowcy/produkcja, nie IT – nawet gdy w tytule jest „programista”. Norweskie/szwedzkie „Servitor”, „Tekniker”, „Utvikler” w polskim tytule = nieprzetłumaczony tytuł (title_foreign).
- Wymagane lata doświadczenia (z polskich wymagań po kontroli AI, nie „mile widziane”): od 5 lat oferta idzie do „Dla fachowców” (`required_years`, `SENIOR_YEARS`).
- Proste prace mają dwa poziomy (DECISIONS D18): „Z doświadczeniem”, gdy ogłoszenie albo sprawdzone polskie wymagania żądają doświadczenia (nie „mile widziane”), inaczej „Bez doświadczenia”. Uprawnienia nie są doświadczeniem.
- Gdy oferta ma polski opis po kontroli AI, poziom liczy się tylko z jego wymagań („mile widziane”, „atut”, „plusem”, „niewymagane”, „nie trzeba”, „nauczymy”, „najlepiej z doświadczeniem”, „lub chęć nauki”, „brak doświadczenia nie wyklucza” = nie wymóg; „wymagane X; Y mile widziane” = wymóg). Obcy tekst decyduje tylko bez sprawdzonego opisu (audyt 14.12: 169 ofert z „mile widzianym” doświadczeniem miało etykietę „Z doświadczeniem”).
- Ogólny polski tytuł („Pracownik …”) jest „Dla fachowców” tylko wtedy, gdy sprawdzone wymagania żądają uprawnień, dyplomu albo certyfikatu, albo 5+ lat doświadczenia. Słowo zawodu w środku tytułu („…testów elektrycznych”) ani zawodowo brzmiący obcy tytuł tego nie zmienia (audyt 14.12).
- **Audyt 20.12.2026 (2), przyczyny błędnej klasyfikacji** (oferta kierownicza i nauczyciele z „Bez doświadczenia”, kelner w Oslo bez norweskiego):
  - **Kod zawodu z ogłoszenia był ignorowany.** NAV i JobTech podają kod STYRK-08. Kody 0–3 (wojsko, kierownicy, specjaliści, technicy) to zawsze „Dla fachowców”, a ich grupa wyznacza kategorię (kierownik, inżynier, zdrowie, IT, edukacja, biuro). Kod zastępuje grupę z AI, gdy jej nie ma (więc działa też bez opisu).
  - **„Bez doświadczenia” było domyślne.** Brak wzmianki o doświadczeniu w obcym tekście dawał etykietę „Bez doświadczenia”. Teraz etykieta wymaga dowodu: tytuł prostej pracy (lista słów, także sklep, gastronomia, sezon, dostawy), kod zawodu 5–9, polski tytuł agencji („Pracownik…”, „Osoba do prac…”) albo wprost „bez doświadczenia / przeszkolimy / no experience”. „Quereinsteiger” czy „mile widziane” bez dowodu to „Z doświadczeniem”. Sprawdzony polski opis nadal rozstrzyga sam (brak wymaganego doświadczenia w wymaganiach = „Bez doświadczenia”).
  - **Studia w sprawdzonych wymaganiach** („wykształcenie wyższe”, „magister”, „licencjat”) = „Dla fachowców”, chyba że to polski tytuł prostej pracy.
  - **Nowe słowa specjalistów:** Lehrperson/Lehrkraft, pedagog (DE), sosionom, logopeda, Unterassistent, kierowanie/„lede”/Leader, Fachverantwortliche, Fagdirektør i inne -direktør/-direktor.
  - **Język kraju przy pracy z klientem** (`implied_language`): kelner, kasjer, sprzedawca, recepcja, opieka, obsługa klienta, kurier/taksówka w NO, SE, DK, DE, AT, NL, IS bez języka w wymaganiach dostają w `languages_required` wpis „komunikatywny” z `inferred: true`, a na liście wymagań adnotację „prawdopodobnie wymagany – praca z klientem”. To wnioskowanie z rodzaju pracy, nie cytat z ogłoszenia (CH i BE pomijamy: kilka języków urzędowych). Oferty nie zdejmujemy.
  - **Dlaczego kontrola tego nie złapała:** kontrola (`app review`) sprawdzała stawkę, kraj, tytuł, ważność i opis, ale nigdy samej etykiety „Bez doświadczenia”. Jedyną obroną były reguły klasyfikacji, a te miały dziury (kod zawodu ignorowany, domyślne „Bez doświadczenia”). Błędy wychodziły dopiero przy ręcznym przeglądzie albo audycie.
  - **Stały test sensu (od 20.12.2026, bez AI, 0 zł):** po `score`, w każdym `app review` (log przebiegu dziennego, pole `suspect_none`), sprawdzamy wszystkie oferty „Bez doświadczenia” pod kątem niezależnych sygnałów specjalisty: kod zawodu 0–3, tytuł specjalisty, studia, 2+ lata albo wymagane doświadczenie w sprawdzonych wymaganiach. Raport: liczba podejrzanych, w tym na stronie, rozkład sygnałów, 15 losowych przykładów i lista tych na stronie. Oczekiwane 0. Każda pozycja to luka w regułach: poprawka reguły + test + wpis tutaj.
- **Skan 19.12.2026** (wszystkie 3 129 ofert ze strony):
  - Kontrola (`app review`) najpierw przelicza sekcję, poziom i branżę (`score`). Polski tytuł, opis i grupa zawodu powstają po porannym pobraniu, więc wcześniej oferta trafiała na stronę z wczorajszą klasyfikacją (np. lekarz rodzinny, kierownik i dyrektor w „Bez doświadczenia”).
  - Nieprzetłumaczony tytuł łapany także wtedy, gdy pierwsze słowo jest częścią obcego złożenia („Mekaniker” z „Bilmekaniker”, „Lege” z „Legevaktslege”) albo stoi po skrócie („HMS-ansvarlig”, „IT-samordnare”, „HR Business Partner”). Polskie ogłoszenia agencji (polski opis) nie są tak oznaczane.
  - „Udokumentowana praktyka w …” = wymagane doświadczenie.
  - Sekcja IT tylko przy całym słowie: „Lux Städ”, „Benelux” (ux) ani „Audit Manager” (it manager) to nie IT.
  - Miasto w ofertach polskich agencji (nie podają go w danych; na karcie był polski tytuł bez miejsca): `score` bierze je z tytułu („…, Soltau, Niemcy”, „Praca lakiernik Augsburg Niemcy”) albo z kodu pocztowego w opisie („99326 Stadtilm”). Dwa miasta, sam region albo brak pewnego wzorca = bez miasta (bez zgadywania, bez AI).
  - Wymagane języki z poziomem (`languages_required`): `score` czyta je ze sprawdzonych polskich wymagań (`required_languages`): CEFR z tekstu (A1–C2) albo „biegły / dobry / komunikatywny / podstawowy”; „mile widziane”, „atut”, „najlepiej” = nie wymóg; „angielski lub niemiecki” = wystarczy jeden (`alt`). Bez AI. Wcześniej pole wypełniały tylko dwa źródła (puste w 624 z 625 ofert od 12 000 zł).
  - Audyt czyta sprawdzony polski opis (jak `score`), więc nie pokazuje fałszywych różnic poziomu.
- **Audyt wszystkich ofert ze strony** (`app audit`, co tydzień w niedzielę): każde przesunięcie sekcji lub branży jest sprawdzane. Każdy znaleziony błąd = nowa reguła i test w `engine/tests/`, nie ręczna poprawka.

## 5a. Oferty bez stawki w ogłoszeniu (decyzja właściciela, 12.2026)
- Gdy ogłoszenie nie podaje stawki, a dla kraju i branży oferty jest oficjalne minimum (ustawa albo ogólnie obowiązująca umowa zbiorowa), oferta może trafić na stronę.
- Na karcie zawsze widać: **„Stawka nie podana w ogłoszeniu”**, kwotę „min. …” i dopisek, że to minimum w tej branży w tym kraju, do ustalenia z pracodawcą, a nie stawka z ogłoszenia.
- Takie oferty są na liście za ofertami z prawdziwą stawką.
- Branżę przypisuje kod według reguł (bez AI). Obie kontrole AI dostają tę branżę i zgłaszają błąd, gdy stanowisko do niej nie pasuje albo gdy ogłoszenie jednak podaje kwotę, której nasz system nie odczytał. Wtedy oferta nie trafia na stronę.
- Brak minimum dla kraju i branży = oferta czeka, jak dotąd. Minima edytujesz w panelu (Ustawienia).
- **Minima regionalne (Szwajcaria, kantony GE, BS, NE, JU, TI)**: kontrola ustala kanton z miasta w ogłoszeniu (oficjalny wykaz gmin BFS, `engine/app/regions.py`) i zapisuje go w `jobs.region`. Minimum kantonu ma pierwszeństwo przed ogólnokrajowym. Nie dotyczy branż z ogólnokrajową umową zbiorową (budowa, sprzątanie, hotele), bo tam obowiązuje umowa. Miasto niejednoznaczne (np. „Gossau” w dwóch kantonach) albo brak miasta = bez kantonu, czyli tylko minimum ogólnokrajowe.
- **Szacunek z urzędu statystycznego (Szwajcaria – BFS LSE 2024; Norwegia – SSB 2025; Szwecja – SCB 2025)**: tylko gdy nie ma oficjalnego minimum. Krok `occupation` (codziennie, przed opisem): Claude dwa razy, niezależnie, przypisuje ofertę do grupy zawodów z zamkniętej listy BFS. Grupa zostaje tylko przy zgodzie obu klasyfikacji, inaczej oferta czeka. Kwota pochodzi wyłącznie z tabeli BFS (25. centyl – mediana, kanton → duży region BFS, inaczej cała Szwajcaria). Kontrola opisu dostaje nazwę grupy i zgłasza `occupation:`, gdy nie pasuje do stanowiska. Wtedy oferta nie trafia na stronę. Na karcie: „Stawka nie podana w ogłoszeniu”, „zwykle X–Y zł” i dopisek o szacunku ze źródłem kraju (`wage_estimates.source_label`). Norwegia i Szwecja: tylko cały kraj (urzędy nie podają centyli według regionu i zawodu razem). Holandia (CBS 2025, stawka godzinowa, BRC 2014) i Niemcy (Entgeltatlas BA 2025, KldB 2010 grupa × poziom wymagań, np. „513-1” = magazyn, pomocnik): też cały kraj, bez grup z 25. centylem poniżej płacy minimalnej. Irlandia bez szacunku (brak centyli według zawodu w CSO). Dania (Danmarks Statistik LONS20, 2025, DISCO-08, stawka godzinowa ze składką emerytalną i dodatkiem urlopowym – zaznaczone w źródle) i Kanada (Job Bank 2024–2025, NOC 2021, cały kraj): od 20.12.2026. Kanada: przed ofertami z CA trzeba dodać minima prowincji (mają pierwszeństwo).

## 6. Nocny przegląd (`app spotcheck`)
Co noc 30 losowych ofert ze strony jest sprawdzanych na stronie źródła:
- ogłoszenie zniknęło → oferta „wygasła”;
- nie ma już naszej kwoty → oferta wraca do przejrzenia.

## Ile razy oferta jest sprawdzana
1. Odczyt stawki przy pobraniu (kod).
2. Kontrola opisu w kodzie przy każdym podejściu, a potem codziennie dla każdej oferty na stronie.
3. Dwie niezależne kontrole AI przy każdym podejściu (najwyżej 2 podejścia; uwaga o branży, grupie zawodu albo o naszym odczycie stawki nie wywołuje ponownego pisania – to błąd danych, oferta czeka w panelu), a potem ponownie co kilkanaście dni (100 opisów dziennie).
4. Warunki publikacji (tabela w pkt 5): **codziennie, także dla ofert już na stronie**.
5. Losowy nocny przegląd na stronie źródła.

Testy tych reguł, w tym absurdalne przypadki (1 €/mies., 2600 €/h, NOK w Holandii, hasło zamiast tytułu, AI zmieniające stawkę, opis po niemiecku, e-mail w opisie, duplikaty), są w `engine/tests/test_absurd.py`.

- **Sekcja (proste prace / specjaliści)**: o „Specjalistach” decyduje tytuł (oryginał, potem polski tytuł) albo grupa zawodu z kroku `occupation`: pierwsza cyfra 1–3 (kierownik, specjalista, technik) = Specjaliści, nawet gdy tytuł w obcym języku nie pasuje do listy słów. Liczone przy każdym `score`.
- **Kraj pracy (od 19.12.2026)**: import NAV bierze kraj z pola „miejsce pracy” w ogłoszeniu, a nie zakłada Norwegii. Kraj spoza listy obsługiwanych = `country_unsupported`. Kontrola sprawdza też tytuł (oryginalny i polski): nazwa innego kraju („Cyprus”, „Spain”, „på Island”, „w Hiszpanii”) = `country_mismatch`. Przymiotniki języka („Norwegian-speaking”), części kraju („Nord-Norge”) i tytuły z kilkoma krajami, w tym naszym („UK/Ireland”), nie są błędem. Testy: `engine/tests/test_country.py`.
- **Niska stawka (od 19.12.2026, D20)**: miesięcznie w zł poniżej progu „min.” kraju z Ustawień = `pay_low`. Oferta nie jest odrzucana, czeka w panelu na Twoją decyzję. Zatwierdzona ręcznie zostaje na stronie.
- **Część etatu**: oferta na część etatu (harmonogram „part” w faktach) nie dostaje szacunku z urzędu statystycznego, bo ten jest dla pełnego etatu. Bez stawki i bez minimum = `no_salary`, oferta schodzi ze strony.


## Test modeli AI (`app judge`, od 2026-12-21)

Tylko pomiar – nie zmienia ofert ani strony. Różne modele (Haiku w chmurze, model lokalny w Ollama, inne API)
oceniają stały zestaw 400 ofert (150 strona bez dośw., 100 strona z dośw., 150 czekających) tą samą instrukcją co `exp-audit` (doświadczenie,
kwalifikacje, prosta praca, cytat, kraj pracy, czy podano kwotę). Werdykt „wymagane” liczy się tylko z cytatem, który stoi w ogłoszeniu.
`app judge-compare` pokazuje, gdzie modele się różnią; z tego wybieramy model do codziennej kontroli.

**Wynik 21.12.2026 (400 ofert, Haiku 5.5 i Gemma 4 26B lokalnie):** reguły na stronie („Bez doświadczenia”)
ok. 2% błędów, w czekających ok. 10%; Gemma = jakość Haiku. Poprawione reguły (test `test_test_modeli_21_12.py`):
„Wymaga… doświadcz…”, „Minimum 1,5 roku doświadczenia”, „… warunek konieczny”, „You are an experienced…”,
„søker … med erfaring”, wymóg z dopiskiem „, gärna …” albo atutem w nawiasie, sekcje „Vi ser etter deg som”
i „What makes you the perfect candidate”, „Keine Vorkenntnisse erforderlich” = bez doświadczenia. Instrukcja
modeli: szkoła średnia, wózek widłowy, zaświadczenia to nie wymagane kwalifikacje (fałszywe alarmy obu modeli).
Poprawka tego samego dnia: pierwsza wersja zdejmowała każdy nawias, także „(meriterande men inget krav)”, i
5 dobrych ofert na stronie dostało „Z doświadczeniem” – teraz pomijany jest tylko nawias warunkowy („(har du …)”),
a nagłówek sekcji wymagań musi być krótką linią (zdanie „Vi ser etter deg som trives …” we wstępie to nie nagłówek).
Polski opis „Nie są wymagane wcześniejsze doświadczenie” (Crew, CH) czytany był jako wymóg, bo reguła znała tylko
„nie jest wymagane”; teraz także „nie są / nie było wymagane” i „nie są konieczne”.
Qwen (21.12, wieczór) znalazł na stronie „Bartender – Säsongsarbete” z „söker rutinerad och engagerad bartender”:
przymiotnik „rutinerad / rutinert / dreven / erfaren / erfarne” zaraz po „söker / søker” to wymóg doświadczenia
(ok. 25 ofert, m.in. 20 ofert „Life søker selger” w „oczekuje”). „Både med och utan erfarenhet” i „både dig som har
… och dig som …” zostają bez doświadczenia. Łagodzące „viktigste” działa teraz tylko jako „det viktigste” /
„viktigste er”, bo „vår viktigste rolle” opisuje stanowisko, a nie wymóg.

**Test tłumaczeń modelem lokalnym (21.12.2026)**: `tr-export` (Actions → „Test modeli AI” → tr-export) zapisuje
20 ofert ze strony z gotowym opisem Haiku (najwyżej 4 z kraju). `tr-run` na komputerze właściciela pisze opis
modelem z Ollamy przez ten sam `draft_batch` (ten sam prompt `DRAFT_SYSTEM`, ten sam schemat) i puszcza wynik
przez darmowe kontrole `draft_issues`. `tr-compare` daje Markdown: oryginał, Haiku, model lokalny. Nic nie trafia
do bazy ani na stronę. Koszt: 0 zł (prąd). Opcja `--no-think` (judge, tr-run) wyłącza ukryte rozumowanie
modelu przy tym samym prompcie – test, czy szybszy model trafia tak samo.

**Pełny przegląd modelem lokalnym (od 21.12.2026)**: Actions → „Test modeli AI” → `export-all` zapisuje wszystkie
aktywne oferty (strona + oczekujące, opis do 3500 znaków) od najważniejszych: strona „bez doświadczenia”, strona
„z doświadczeniem”, strona fachowcy, potem oczekujące w tej samej kolejności. Na komputerze `judge --input
all_jobs.jsonl` (przerwany przebieg rusza od miejsca przerwania). Wyniki trafiają do `model_verdicts`; statusy ofert
się nie zmieniają, raport rozbieżności z regułami idzie do właściciela.

## Nowe źródła z `ats-discover` (2026-12-20)
Firmy znalezione w Recruitee/Greenhouse/Personio wchodzą z `only_basic` (bez specjalistów) i krajami docelowymi. Slug z zgadywania jest przyjmowany tylko po zgodności nazwy firmy w ATS. Oferty przechodzą te same kontrole co reszta.
- **Przegląd zapisu (20.12.2026)**: z 185 dodanych firm 50 wyłączono (`is_enabled=false`): inne firmy o tej samej nazwie lub same oferty biurowe (Cresta, Teneo, Tide, Skatteetaten…). Reguła w `promote`: firma wchodzi tylko, gdy choć jeden tytuł to prosta praca (`SIMPLE_TITLE`) i nie jest biurowy (`OFFICE_TITLE`); Personio bez rozpoznanego kraju dostaje DE/AT/CH zamiast wszystkich krajów; nieznany ATS jest pomijany zamiast przerywać zapis. Wyłączone źródła zostają w tabeli, więc kolejny `--apply` ich nie doda. **22.12.2026**: 12 firm z Teamtailor (Maersk, Rema 1000, SalMar…) ma w robots.txt zakaz `/jobs.rss` – wyłączone; `_probe` sprawdza robots.txt po trafieniu i takiej firmy nie dodaje. Testy: `engine/tests/test_ats.py`. Koszt: 0 zł (sam kod).
- **Audyt CH (20.12.2026, drugi)**: na „Bez doświadczenia” w CH trafiały: praktyki i nauka zawodu (Lidl, QUALIPET), prace magisterskie (Eawag), Zivildienst i oferty dla osób z rentą IV (nie dla cudzoziemców), fachowcy z dyplomem (murarz, stolarz, FaGe, kucharz EFZ/CFC/HF), naukowcy i kadra („Scientist”, „VP of Design”, „Lead”), nauczyciele zastępczy. Reguły: kod `not_adult_job` (oferta zostaje w „oczekuje”, bez opisu AI), `ch_qualified` (EFZ/CFC/HF/FH/Fachperson = fachowiec; EBA/AFP/asystent = z doświadczeniem), niemieckie i francuskie nazwy fachowców w `SPECIALIST_TITLE` (z wyjątkiem pomocników: Hilfs-, -helfer, aide), nowe słowa w sekcji „Specjaliści” (nauka, zdrowie, kierownicy, tłumacze). Testy: `engine/tests/test_audyt_ch_20_12.py`.
- **Audyt doświadczenia (20.12.2026, trzeci)**: w „Bez doświadczenia” zostawały oferty, gdzie wymóg doświadczenia stoi inaczej niż „mile widziane”. Reguły: (1) nagłówki bloków opcjonalnych („Meriterande:”, „Von Vorteil:”, „Nice to have:”, „Dine fordeler”) oznaczają wszystkie linie pod nimi jako niewymagane (`mark_optional_blocks`), (2) więcej sformułowań „nie wymóg” w językach źródeł (gerne, idealerweise, helst, gärna, bij voorkeur, souhaité, hilfreich, ikke nødvendig…), (3) tytuł z „Erfaren / Experienced / med erfaring / erfahrene” nie może być „Bez doświadczenia”. Testy: `engine/tests/test_audyt_ch_20_12.py`.
- **Próba AI (`exp-audit`, od 20.12.2026)**: krok ręczny w Actions („exp-audit”). Losowe 200 ofert (50% „Bez doświadczenia”, 25% „Z doświadczeniem”, 25% fachowcy) ocenia Haiku 5.5: doświadczenie i kwalifikacje (required / preferred / none), prosta praca, dosłowny cytat. Werdykt „wymagane” liczy się tylko, gdy cytat naprawdę stoi w ogłoszeniu (kod sprawdza). Raport pokazuje rozbieżności z naszą klasyfikacją, nic nie zapisuje ani nie publikuje. Twardy limit tokenów wejścia (600 tys.). Z rozbieżności powstają reguły w kodzie, żeby AI było potrzebne coraz rzadziej. Testy: `engine/tests/test_exp_audit.py`.
- **Wyniki próby AI (20.12.2026, 200 ofert, 152 ocenione)**: 17 z ok. 75 ocenionych „Bez doświadczenia” miało wymagane doświadczenie (m.in. Truckförare, sprzątanie SE/NO, operatorzy wózków NL). Przyczyny i reguły: (1) polski opis AI pomijał wymóg z oryginału – jawny wymóg doświadczenia w oryginale wygrywa z polskim „brak” (`reclassify`); (2) zdanie „Du har tidigare erfarenhet av…” stoi we wstępie, poza sekcją „Krav” – `EXPERIENCE_HAVE` skanuje cały tekst bez sekcji „Oferujemy”, pomija „mile widziane”, pytania i dopiski („det viktigaste”, „vi lär dig”, „opplæring”); (3) „erfaring frå”, „bij voorkeur”/„pré”. Szkoła podstawowa lub średnia („gymnasieutbildning”, „videregående”) nie jest kwalifikacją, więc ocena AI „kwalifikacje wymagane” przy takich zdaniach nie jest błędem naszej reguły. Testy: `engine/tests/test_audyt_ch_20_12.py`.
- **Poprawka `not_adult_job` (20.12.2026, noc)**: pierwsza wersja łapała też „student”, „trainee” i „Vikariat”: blokowała realne oferty (pielęgniarka lub student medycyny, programy trainee gmin, „Prosjektleder … studententreprenørskap”) i robiła ze sprzątania na zastępstwo „nauczyciela”. Teraz kontrola dotyczy tylko jednoznacznych przypadków (nauka zawodu, praktyka, praca dyplomowa, Zivildienst, renta IV), a „Vikariat” liczy się jako nauczyciel tylko z KLP/FLP. Testy w `test_audyt_ch_20_12.py`.
- **Druga próba AI (20.12.2026, noc)**: z ok. 70 ocenionych „Bez doświadczenia” 12 miało wymagane doświadczenie. Nowe reguły: doświadczenie opisane czasownikiem („Du har arbetat i produktionsmiljö”, „je hebt gewerkt”, „you have worked”) i wymóg lat poza sekcją wymagań („Je hebt 1 tot 3 jaar werkervaring…”, tylko ze znacznikiem wymogu, do 10 lat). Prawo jazdy na wózek (truckkort) i szkoła średnia nie są doświadczeniem, więc takie rozbieżności AI pomijamy. Testy: `engine/tests/test_audyt_ch_20_12.py`.

## Weryfikacja doświadczenia od 22.12.2026 (DECISIONS D23)
1. Pobranie oferty → reguły w kodzie (stawka, kraj, ważność, duplikat, regex doświadczenia na oryginale).
2. Oferta prosta bez twardego błędu → AI-sędzia (Haiku, Batch) czyta oryginał: doświadczenie wymagane / mile widziane / brak + dosłowny cytat (kod sprawdza cytat).
3. Polski opis (Haiku, Batch, 2 kontrole) – trzeci głos.
4. Etykieta = większość z 3 głosów; brak większości → „Z doświadczeniem” + lista rozbieżności → nowe reguły.
5. Limit 50 zł/mies. na Claude API (`ai_budget`, koszt kroków w `ai_usage`, `engine/app/budget.py`). Dzienna pula = (limit − wydane przed dziś) / dni do końca miesiąca; oferty ponad pulę czekają do jutra, najlepsze idą pierwsze. Nowe opisy mają pierwszeństwo przed ponowną kontrolą starych.
6. Co tydzień próbka ze strony, cel < 1% błędów.
7. Wdrożenie (22.12.2026): krok Actions „AI-sędzia doświadczenia” (`python -m app verify`, po opisach, przed kontrolą ofert) ocenia raz każdą prostą ofertę ze stawką lub szacunkiem, w ważnym terminie (instrukcja `judge.SYSTEM` z testu 400 ofert, bez zmian definicji D18). Werdykt w `model_verdicts`. Głosowanie: `scoring.vote_level` – głos AI liczy się tylko z cytatem sprawdzonym przez kod (dla „required”). Raport w logu: które oferty zmieniłyby etykietę, z cytatem. Etykiety zmieniają się dopiero po „Tak” właściciela: `ai_budget.apply_votes = true`.

### Poprawki 22.12.2026 (raport AI-sędziego i wątek Instagrama)
- Język: „nie muszą znać języka niemieckiego”, „bez znajomości języka” = nie wymóg (`classify._OPTIONAL`). Przesuwa 1 ofertę (giętacz stali, Worms). Test: `test_jezyk_nie_musza_22_12.py`.
- Głosowanie D23: głos reguł bierze poziom z `classify_full` na oryginale (tytuł „Senior”, lata, fachowiec), a głos AI liczy też wymagane kwalifikacje (dyplom, Abschluss, fagbrev) z cytatem. Pierwszy raport (762 oferty) pokazał oferty „Pflegehelfer/in SRK” i „Senior Product Designer” przesuwane do „bez dośw.” – po poprawce zostają. Test: `test_d23_votes.py`.


## Kolejka AI: proste prace pierwsze (2026-12-22)
Napływ nowych ofert (ok. 1000+/dzień) przekracza dzienne limity: tytuły 400, grupa zawodu 500, opisy 300. 22.12 czekało 7343 tytułów, a 428 prostych ofert z CH bez stawki nigdy nie trafiło do klasyfikacji grupy zawodu (limit zjadały nowsze oferty z innych krajów). Szacunki D17 działają (199 nowych ofert CH dostało grupę w 2 dni), ale kolejka ich nie nadąża. Zasada: tłumaczenie tytułów i grupa zawodu biorą najpierw oferty bez doświadczenia / proste (D21), potem proste z doświadczeniem i fachowców, specjalistów na końcu. Opisy już tak działały (D19). Koszt: 0 zł więcej – te same limity, inna kolejność. 79% ofert CH bez stawki to specjaliści – oni z założenia (D21) nie dostają szacunku.
- Głos AI z kwalifikacją: cytat o prawie jazdy kat. B, „mbo denkniveau”, „willingness to obtain” nie jest kwalifikacją (`scoring.NOT_QUALIFICATION`). Raport 22.12 (1144 ocenione oferty): 2 oferty czekające i 1 na stronie fałszywie szły do „z dośw.”.
- AI-sędzia ocenia wszystkie proste oferty (strona + kolejka), także bez stawki – filtr „stawka albo grupa zawodu” pomijał 829 z 847 nieocenionych ofert ze strony (22.12). Jednorazowo ok. 2 750 ofert ≈ 2,3 zł.

## Numer oferty (2026-12-23)
Każda oferta ma krótki numer `jobs.ref` (np. #12345), nadawany przez bazę kolejno – istniejące oferty dostały go przy migracji, nowe dostają przy zapisie. Panel pokazuje numer na liście i w szczegółach; wyszukiwarka panelu znajduje ofertę po „12345”, „#12345” albo „GBJ-12345” w każdej zakładce. Używaj go w raportach i rozmowach zamiast uuid. Strona publiczna numeru jeszcze nie pokazuje.

## Filtr „Bez języka obcego” i audyt 24.12.2026
- **Filtr na stronie ofert** (`/premium?bezjez=1`, `web/src/lib/filters.ts` `needsLanguage`): pokazuje oferty bez żadnego wymaganego języka poza polskim. Wymóg = wpis w `languages_required` (też „prawdopodobnie wymagany” i „angielski lub norweski”) albo etykieta języka w wymaganiach z oryginału. „Mile widziany” język nie jest wymogiem, więc taka oferta zostaje w filtrze. Bez AI, koszt 0 zł.
- **Język w formie „po szwedzku”** (`classify._LANG_CTX`): „Umiejętność wyrażania się po szwedzku”, „instrukcje po norwesku lub angielsku”, „wystarczy angielski” nie trafiały do `languages_required` (brak słowa „język”). Dotyczyło 36 ofert „Bez doświadczenia” na stronie.
- **Język z etykiet oryginału** (`classify.label_languages`): etykieta „niemiecki B1” z ogłoszenia trafia też do `languages_required`, gdy polski opis AI wymóg pominął.
- **„Du trenger verken fagbrev”** (`requirements.NICE_OR_NOT`: trenger ikke/verken, kreves ikke, behöver inte, brauchst kein) = nie wymóg; wcześniej etykieta „papiery zawodowe”.
- **Papiery zawodowe jako warunek = Specjaliści** (`classify.required_trade_papers`): tylko gdy zgadzają się oba źródła – etykieta z oryginału (papiery zawodowe / zawód z dyplomem / studia / uprawnienia) i sprawdzony polski wymóg („wykształcenie zawodowe”, „dyplom zawodowy”, „świadectwo czeladnicze”, „bachelor”). Nie: wózek, prawo jazdy, MBO, „mile widziane”, „doświadczenie może zastąpić”. Przykłady: „świadectwo instalatora rur”, „dyplom zawodowy elektromechanik”.
- Testy: `engine/tests/test_jezyk_24_12.py`, `web/src/lib/filters.test.ts`.
