# Źródła ofert: dokumentacja, licencje, status

Zasada: **przed każdą integracją** czytam aktualną dokumentację i warunki, wpisuję link tutaj i dopiero potem piszę kod.
Kolumna „Zweryfikowane” mówi, czy dokumentację faktycznie sprawdzono w trakcie implementacji. „Nie” oznacza, że to założenie z briefu.

| Źródło | Kraj | Dokumentacja | Licencja / warunki | Klucz | Status | Zweryfikowane |
|---|---|---|---|---|---|---|
| NBP – kursy walut (tabela A) | – | https://api.nbp.pl/ | dane publiczne | nie | ✅ działa (`python -m app fx`) | tak, 2026-11-27 (odpowiedź zapisana w `engine/tests/fixtures/nbp_table_a.json`) |
| **AB Job Service** (agencja, NL: produkcja, magazyn, ogrodnictwo) | NL | publiczne REST API WordPressa `abpraca.pl/wp-json/wp/v2/oferta-pracy` + strona oferty | brak licencji: publiczne ogłoszenia agencji. Potwierdzić zgodę przy rozmowie partnerskiej. robots.txt: brak zakazów | nie | ✅ działa (adapter `wp_rest`, 31/31 ofert ze stawką i miastem) | tak, 2026-11-27 |
| Arbetsförmedlingen JobTech JobSearch (Platsbanken; też proste zawody: sprzątanie, kuchnia, magazyn) | SE | https://jobsearch.api.jobtechdev.se (OpenAPI v1.37.0 sprawdzone) | CC0 (wg briefu). **Nie zweryfikowano**: domeny z warunkami są zablokowane w sieci sesji | nie | ✅ działa (adapter `jobtech`, 16 prostych zawodów × 50 ofert). Uwaga: ogłoszenia prawie nigdy nie podają kwoty, więc „stawka do ustalenia” | API tak, licencja nie |
| Adzuna | DE, AT, NL, CH?, NO | https://developer.adzuna.com | komercyjne warunki, atrybucja „Powered by Adzuna”, limity darmowego planu | tak (App ID + Key) | ⬜ Faza 1 (stub bez klucza) | nie |
| NAV pam-stilling-feed | NO | https://navikt.github.io/pam-stilling-feed | warunki API NAV; bez ofert z Finn.no | tak (JWT) | ⬜ Faza 3 | nie |
| Lapland Staff (Lapland Hotels & Safaris) | FI | strona laplandstaff.fi/en/job-openings (lista renderowana w HTML, aplikacje przez Talentadore) | robots.txt bez zakazów | nie | ⏸ teraz 1 oferta (zima zamknięta); adapter przed rekrutacją letnią (II–IV) | tak, 2026-11-28 |
| Työmarkkinatori | FI | (formularz KEHA) | wymaga akceptacji warunków; stare API wygasa 05/2027, integrujemy się tylko z nowym | tak | ⬜ Faza 4 | nie |
| Jobnet | DK | do zbadania | ? | ? | 🔍 do zbadania | nie |
| job-room.ch (SECO) | CH | brak publicznego API; wewnętrzne API strony | strona ma ochronę przed botami (Cap captcha) | – | ❌ nie scrapujemy; ewentualnie oficjalny dostęp przez SECO | tak, 2026-12-10 |
| **ATS pracodawców**: Recruitee, Greenhouse, Personio (adapter `ats.py`) | NL, BE, AT, DE, CH… | [Recruitee](https://docs.recruitee.com/reference/offers), [Greenhouse](https://developers.greenhouse.io/job-board.html), [Personio](https://developer.personio.de/docs/retrieving-open-job-positions) | oficjalne publiczne API do publikacji ofert pracodawcy, bez klucza; robots.txt bez zakazów | nie | ✅ 12 pracodawców prostych prac (Leonardo Hotels, Newrest, Aviapartner, dnata, DPD, Aramark, Ruby Hotels, Vapiano, HANOS, Bidfood, FEBO, GEODIS) + 24 firmy technologiczne dla zakładki Specjaliści (SumUp, Grafana Labs, Elastic, Raisin, Catawiki, Solaris, Proton, Wolt, HelloFresh, Flix, N26, Celonis, Adyen, Databricks, Datadog, MongoDB, Stripe, Intercom, Bitpanda, Scout24, Staffbase, Truecaller, GitLab, commercetools). Stawka tylko, gdy dotyczy kraju oferty | tak, 2026-12-10 |
| **Bundesagentur für Arbeit** (urząd pracy DE, adapter `bundesagentur`) | DE | https://jobsuche.api.bund.dev | robots.txt `Allow: /`; publiczny klucz z dokumentacji; warunki użycia niezweryfikowane (sesja bez dostępu) | publiczny | 🟡 adapter gotowy, kształt odpowiedzi z OpenAPI, test na żywo w pierwszym przebiegu Actions; limit 300 ofert/przebieg | częściowo, 2026-12-20 |
| **Odkrywanie firm w ATS** (`python -m app ats-discover`, krok `ats-discover` w daily.yml) | CH, NO + seed DE/AT/NL/BE/Nordyki | sondowanie slugów z nazw i domen firm w publicznych API Recruitee/Greenhouse/Personio; slug przyjęty tylko, gdy nazwa firmy w ATS pasuje | j.w. (oficjalne API bez klucza) | nie | ✅ narzędzie gotowe; `--apply` dodaje źródła z `only_basic` | tak, 2026-12-20 |
| **Mr Apple (NZ)** (`greenhouse_mrapple`) | NZ | publiczne API Greenhouse, oferty sezonowe pakowni/sadu; kraj z konfiguracji (lokalizacja „ALL”) | oficjalne API bez klucza | nie | ✅ 2026-12-20, pierwsze źródło spoza Europy. Duże firmy AU/NZ/CA (Woolworths, Coles, Fonterra, Maple Leaf) mają Workday/PageUp – jeszcze nieobsługiwane | tak, 2026-12-20 |
| **Strony kariery z JobPosting (schema.org)** (adapter `jsonld.py`) | CH | mapa ofert (sitemap) + JSON-LD na stronie oferty | dane publikowane dla wyszukiwarek ofert; tylko adresy dozwolone w robots.txt; bez sekcji benefitów i kontaktów rekruterów | nie | ✅ Migros (mapa ma tylko ok. 90 aktualnych ofert; `/api` i `/search` zakazane), ALDI SUISSE (ok. 50 ofert) | tak, 2026-12-10 |
| **Lidl Schweiz** (team.lidl.ch, adapter `jsonld_sitemap`) | CH | mapa `/de/sitemap-jobs.xml` + JSON-LD na stronie oferty | dane publikowane dla wyszukiwarek ofert; robots.txt zakazuje tylko `/cps/` | nie | ✅ ok. 250 ofert (głównie sprzedawca/sprzedawczyni, częściowe etaty) | tak, 2026-12-14 |
| **refline** (apply.refline.ch, szwajcarski system rekrutacyjny ok. 120 firm) | CH | mapy podane w robots.txt + JSON-LD | robots.txt: `Allow: /`; [AGB refline](https://www.refline.io/agb.html) nie zakazują pobierania ogłoszeń | nie | ✅ ok. 1550 ofert, bierzemy tylko proste prace (`only_basic`), wersje językowe łączone (`job_key`) | tak, 2026-12-14 |
| **The Living Circle** (hotele, softgarden) | CH | mapa + JSON-LD | robots.txt bez zakazów dla stron ofert | nie | ✅ ok. 25 ofert | tak, 2026-12-14 |
| Tenz (restauracje, Personio XML) | CH | feed Personio | oficjalny publiczny feed | nie | ✅ ok. 15 ofert | tak, 2026-12-14 |
| **SV Group, Tertianum** (SAP SuccessFactors, adapter `successfactors`) | CH | mapa + strona oferty renderowana na serwerze (bez JSON-LD) | robots.txt zakazuje `/services/` (RSS), `/talentcommunity/`; mapa i strony ofert dozwolone | nie | ✅ SV Group ok. 60 ofert CH (gastronomia; oferty z DE odrzucane po kodzie pocztowym), Tertianum ok. 100 prostych (pomoc pielęgniarska, gospodarstwo, kuchnia) | tak, 2026-12-14 |
| **McDonald's Schweiz** (jobs.mcdonalds.ch, `jsonld_sitemap`) | CH | indeks map (restauracja × język), bierzemy `-de-ch.xml` | robots.txt bez zakazów; JSON-LD z adresem | nie | ✅ ok. 180 ofert, głównie „Crew” | tak, 2026-12-14 |
| **fenaco** (LANDI, Volg, TopShop, Ernst Sutter…; system Prospective) | CH | lista ofert `ohws.prospective.ch/public/v1/careercenter/1001859/?offset=N` (po 7) + JSON-LD na jobs.fenaco.com | robots.txt obu domen bez zakazów | nie | ✅ ok. 630 ofert, tylko proste prace (`only_basic`) | tak, 2026-12-14 |
| Honegger (sprzątanie), Dosenbach, Valora, Manor | CH | – | Honegger: Cloudflare „Just a moment”; Dosenbach: robots.txt zakazuje wszystkim (`*` w grupie z botami AI); Valora: aplikacja JS bez danych ofert; Manor: klasyczne SuccessFactors (`career55.sapsf.eu`) | – | ❌ nie obchodzimy zabezpieczeń | tak, 2026-12-14 |
| Coop (SuccessFactors) | CH | j.w. | j.w. | nie | ⏸ strona oferty bez opisu (tylko tytuł, miejsce, wymiar) | tak, 2026-12-14 |
| Swissport, Post CH, Planzer, McDonald's CH | CH | – | robots.txt zakazuje (Swissport `/de`, `/fr`; Post `Disallow: /`) albo 403 | – | ❌ | tak, 2026-12-14 |
| jobs.coop.ch (Coop) | CH | strona kariery SuccessFactors, ok. 3000 ofert | robots pozwala na wyszukiwarkę, zakazuje `/services/` (RSS) | – | ⏸ pominięte: strona oferty nie ma opisu ani stawki (tylko tytuł, miejsce, wymiar), dużo prac do 8 h/tydz. | tak, 2026-12-10 |
| join.com (ATS małych firm) | CH, DE… | mapa ofert w robots.txt | mapa ofert za ochroną Cloudflare (strona „Attention Required”) | – | ❌ nie obchodzimy ochrony | tak, 2026-12-10 |
| randstad.ch, inne agencje pracy tymczasowej CH | CH | – | regulamin Randstad: użytkownik zapewnia, że korzysta z giełdy tylko jako kandydat; zakaz powielania zestawienia treści | – | ❌ | tak, 2026-12-10 |
| jobs.ch / jobup.ch / jobscout24 (JobCloud) | CH | – | robots zakazuje `/api/`; portal ogłoszeń płatnych | – | ❌ nie scrapujemy portali ogłoszeniowych | tak, 2026-12-10 |
| saisonjob.ch | CH | – | robots pozwala | – | ⏸ tylko 13 ofert – za mało | tak, 2026-12-10 |
| fenaco / LANDI (jobs.fenaco.com) | CH | JSON-LD jest, mapy ofert brak | lista ofert ładowana skryptem | – | ⏸ do zrobienia, gdy znajdzie się lista adresów | tak, 2026-12-10 |
| SmartRecruiters Posting API | – | https://developers.smartrecruiters.com/docs/posting-api | **robots.txt `api.smartrecruiters.com` zabrania wszystkim poza LinkedInBot** | nie | ❌ nie używamy (mimo że Accor, Motel One, Hug, Coolblue tam publikują) | tak, 2026-12-10 |
| KRAZ (rejestr agencji) | PL | [instrukcja](https://stor.praca.gov.pl/api/plik/informacja/instrukcja_pobierania_kraz), [specyfikacja v2.1.0](https://stor.praca.gov.pl/api/plik/informacja/specyfikacja_uslugi_kraz), [warunki](https://stor.praca.gov.pl/api/plik/informacja/warunki_udostepniania_informacji_kraz) | bezpłatnie na wniosek; nie modyfikować treści, nie publikować nieaktualnych danych; pobieranie 17:00–07:00, max 20 zapytań/cykl | tak (`ApiKey`) | 🟡 importer gotowy (`python -m app kraz`, co tydzień), **czeka na klucz** | tak, 2026-11-28 (dokumenty) |
| Wykaz agencji UE/EFTA (WPZ) | PL | stor.praca.gov.pl | ? | ? | 🔍 do zbadania | nie |

## Islandia – źródła z repo `iceland-jobs` (do weryfikacji przed portem)
| Portal | Metoda w starym repo | Do sprawdzenia |
|---|---|---|
| alfred.is | Playwright, heurystyczne selektory | regulamin, `robots.txt`, czy jest feed/API |
| EURES (IS) | wewnętrzny endpoint `/api/jv-search/search` z podszytym UA przeglądarki | **nie przenosimy w tej formie**: szukamy oficjalnego dostępu do danych EURES |
| island.is / Vinnumálastofnun | Playwright | regulamin, `robots.txt`, dane otwarte? |
| jobs.is | Playwright | regulamin, `robots.txt` |
| storf.is | Playwright | regulamin, `robots.txt` |

## Wykluczone
LinkedIn, Indeed, Facebook, Instagram (regulaminy zabraniają scrapingu) oraz każdy portal, którego regulamin tego zabrania.

## Zasady techniczne dla scraperów
Czytelny User-Agent z kontaktem (`SCRAPER_USER_AGENT`), sprawdzanie `robots.txt` (wynik w `sources.robots_ok`), rozsądne odstępy między zapytaniami, cache, surowa odpowiedź zapisywana w `raw_jobs`.

## Weryfikacja techniczna kandydatów z katalogu (2026-11-27)
Sprawdzane uczciwym User-Agentem `abroad-jobs-bot`. Strony, które blokują UA udający przeglądarkę, ze szczerym UA odpowiadają normalnie.

| Strona | robots.txt | Technologia / feed | Wniosek |
|---|---|---|---|
| abpraca.pl (AB Job Service) | brak zakazów | WordPress REST `oferta-pracy` (31 ofert), szczegóły w HTML z polami Lokalizacja/Stawka/Start | ✅ podłączone |
| covebo.pl | brak zakazów | WordPress REST `jobs` (~470 ofert) | ⚠️ większość ofert to praca **w Polsce**, a lokalizacja ładuje się przez JS. Wymaga filtra kraju, zanim włączymy |
| injobs.com.pl | brak zakazów | WordPress, brak typu ofert w REST | strona HTML / partner |
| europersonnel.pl | blokuje /admin, /temp | własny CMS | strona HTML / partner |
| jobzone.pl | brak robots.txt | ? | partner |
| praca4u.net | brak zakazów | RSS | sprawdzić: agencja czy agregator |
| otto-workforce.pl | 404/403 | ? | znaleźć właściwą domenę ofert |
| laplandstaff.fi (Lapland Hotels & Safaris) | brak zakazów | WordPress + linki do Talentadore | strona z listą ofert (Talentadore nie ma publicznego feedu) |
| santaclausreindeer.fi | brak zakazów | WordPress, brak typu ofert | ręcznie / partner |
| huskydreams.com | 403 | – | partner |
| saisonjob.ch | blokuje tylko panele | własny CMS | sprawdzić regulamin; partner |
| adsjob.com | brak zakazów | oferty po rejestracji | partner |
| hogastjob.com (AT, hotele) | brak zakazów | ochrona przed botami (Botschutz w polityce prywatności) | ❌ nie używamy |
| hogapage.de (DE/AT/CH, hotele) | zakazuje /jobs/suche* | portal z ogłoszeniami | partner, nie scrapujemy |
| alfred.is (IS) | **zakazuje `/api/*`** i stron z filtrami | – | nie używamy ich API; strony ofert tylko po sprawdzeniu regulaminu |

**Specjaliści ze źródeł urzędowych (od 2026-12-11):** NAV bierze też zawody STYRK z `pro_styrk_prefixes` (IT, inżynierowie, biuro, sprzedaż, kierownictwo, zdrowie), JobTech ma dodatkowe zapytania o IT/biuro/kierownictwo, a FOREM – kody ROME z `pro_code_prefixes` (M18 informatyka). Sekcję „Specjaliści” nadaje silnik po tytule; wszystko konfigurowalne w `sources.config`.
