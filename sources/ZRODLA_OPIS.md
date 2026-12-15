# Skąd są oferty: opis źródeł

Stan bazy: **1836 aktywnych ofert z 11 krajów, w tym 662 z konkretną stawką (tylko źródła zweryfikowane); 1013 pracodawców, z czego 171 z firmowym e-mailem lub telefonem; 24 agencje w CRM (w tym 9 z numerem KRAZ)**. Liczby uzupełnione po pobraniu danych 2026-11-29.

## Oferty ze stawką według krajów
🇳🇱 Holandia 313 · 🇩🇪 Niemcy 209 · 🇦🇹 Austria 69 · 🇳🇴 Norwegia 43 · 🇧🇪 Belgia 9 · 🇫🇷 Francja 5 · 🇸🇪 Szwecja 5 · 🇮🇸 Islandia 4 · 🇩🇰 Dania 3 · 🇨🇭 Szwajcaria 1 · 🇫🇴 Wyspy Owcze 1

Do tego ok. 1140 ofert prostej pracy z państwowych urzędów pracy Norwegii i Szwecji, zwykle bez kwoty (stawka wg układu zbiorowego), za to z pełnymi danymi pracodawcy.

## Jak to działa w skrócie
- Codziennie rano (GitHub Actions) system pobiera oferty ze wszystkich włączonych źródeł, czyści je, przelicza stawki na PLN (kurs NBP) i ocenia (płaca, jakość).
- Bierzemy tylko **pracę za granicą** (oferty w Polsce są odrzucane) i tylko **proste zawody** (produkcja, magazyn, budowa, sprzątanie, gastronomia, rolnictwo, przetwórstwo ryb, transport). Wyjątkiem są agencje, które same wybierają oferty.
- **Nie zgadujemy**: brak stawki w ogłoszeniu oznacza „stawka do ustalenia”, brak informacji o zakwaterowaniu oznacza „brak informacji”.
- **RODO**: nie zapisujemy imion, maili ani telefonów rekruterów. Z opisów usuwamy adresy e-mail i numery telefonów, a kontakt jest w linku do oryginału. W katalogu pracodawców są tylko dane firm.
- Każda oferta ma link do oryginału, nazwę źródła, datę znalezienia i datę ostatniej weryfikacji.

## Zasada wiarygodności (tylko realne oferty)
- Bierzemy oferty wyłącznie od **państwowych urzędów pracy** (NAV, Platsbanken) i od **agencji z potwierdzoną legalnością** (wpis do KRAZ / certyfikat Marszałka) albo zarejestrowanych spółek z historią działalności.
- Oferta, która **zniknęła ze strony agencji**, wygasa u nas automatycznie przy kolejnym pobraniu. Oferta **po terminie aplikacji** też wygasa. Oferty oznaczone przez NAV jako nieaktywne wygasają od razu.
- Źródło bez potwierdzonej wiarygodności jest **wyłączone**, dopóki go nie zweryfikujemy (patrz niżej: Polish Workers).

| Agencja | Potwierdzenie |
|---|---|
| Silverhand | wpis do KRAZ **nr 7822** (Poznań), podawany w ich ogłoszeniach; do potwierdzenia w rejestrze po otrzymaniu klucza KRAZ |
| Eurokontakt Serwis | certyfikat Marszałka Województwa Kujawsko-Pomorskiego (wpis do rejestru agencji), wg ich strony |
| AB Job Service Polska Sp. z o.o. | zarejestrowana spółka, zakwaterowanie z certyfikatem SNF; numer KRAZ do potwierdzenia w rejestrze |
| Carrière International | certyfikat **nr 691** wydany przez Marszałka Województwa Opolskiego (wg ich strony) |
| Gastamo Job Service (KAPIGO Kmiecik i wspólnicy Sp.K.) | zarejestrowana spółka, KRS 0000922106 (Tarnów), w ofertach nazwy niemieckich pracodawców; numer KRAZ do potwierdzenia |
| InJobs | numer **KRAZ 16886** podawany w stopce strony (sprawdzone 2026-12-15); do potwierdzenia w rejestrze po otrzymaniu klucza KRAZ |

## Źródła aktywne

| Źródło | Rodzaj | Kraje | Ofert w bazie | Ze stawką | Jak pobieramy | Uwagi prawne |
|---|---|---|---|---|---|---|
| **Silverhand** (silverhand.eu) | agencja zatrudnienia | DE, NL, AT, NO, BE, IS, DK, CH | 500 | 490 | publiczne REST API WordPressa (wersja PL), pola: kraj, miasto, **pracodawca**, stawka, zakwaterowanie, aktywność | robots.txt bez zakazów; dane rekruterów pomijane; zapytać o zgodę przy rozmowie partnerskiej |
| **AB Job Service** (abpraca.pl) | agencja zatrudnienia | NL | 31 | 31 | REST API WordPressa + strona oferty (pola Lokalizacja/Stawka/Start), koszt zakwaterowania z opisu | robots.txt bez zakazów |
| **Eurokontakt Serwis** (eurokontaktserwis.pl) | agencja zatrudnienia | DE, FR, BE | 8 | 8 | REST API WordPressa (`oferty_pracy`) | robots.txt bez zakazów |
| **Carrière International** (carriere.international) | agencja (KRAZ 691) | NL | 106 | 100 | REST API WordPressa + strona oferty; **pracodawca z tytułu** (Arvato, DSV, Jumbo, Albert Heijn, Hoogvliet) | robots.txt bez zakazów |
| **Gastamo Job Service** (gastamo.pl) | agencja | DE, AT, CH | 40 | 13 | REST API WordPressa + strona oferty, tylko oferty z ostatnich 45 dni; **pracodawca z treści** („firma X GmbH poszukuje…”) | robots.txt bez zakazów |
| **InJobs** (injobs.com.pl) – źródło `injobs_eu` (duplikat `injobs_pl` wyłączony 2026-12-15) | agencja (KRAZ 16886) | DE, AT, NL, CH | ok. 160 (start) | ~95% | REST API WordPressa (wpisy z kategorii „oferty-pracy-za-granica”, zmienione w ostatnich 60 dniach), treść po polsku ze stawką i zakwaterowaniem | robots.txt bez zakazów (sprawdzone 2026-12-15) |
| **NAV**, norweski urząd pracy | oficjalne API państwowe | NO | 571 | 10 | oficjalny feed NAV (pam-stilling-feed), proste zawody wg kodu STYRK08 (51, 6, 7, 8, 9), nieaktywne ogłoszenia automatycznie wygaszane | bezpłatne, [warunki NAV](https://arbeidsplassen.nav.no/vilkar-api); teraz publiczny token, **docelowo prywatny token (mail do NAV)** |
| **Platsbanken / JobTech**, szwedzki urząd pracy | oficjalne API państwowe | SE | 578 | 5 | JobSearch API, 16 prostych zawodów | CC0 wg briefu (domena z warunkami niedostępna z serwera, do potwierdzenia) |
| **Le Forem**, walloński urząd pracy (otwarte dane ODWB) | oficjalne otwarte dane państwowe | BE | do 3000 (z ~15 tys. prostych) | 0 | 1 wywołanie dziennie (`exports/json` Opendatasoft), tylko oferty z `datefindiffusion` ≥ dziś; proste zawody wg kodu DIMECO/ROME (budowa, produkcja, magazyn, kierowcy, sprzątanie, gastronomia, rolnictwo, mechanika), pełny etat, bez wyższego wykształcenia i umów studenckich/flexi; przy limicie najpierw oferty prosto od pracodawców. Zbiór **nie ma stawek ani treści ogłoszenia** – opis składamy tylko z pól źródła. Ok. 94% ofert idzie przez agencje pracy tymczasowej (Accent, Vivaldis, Adecco…) – wtedy pokazujemy nazwę agencji, nie oddziału | **CC BY-SA 4.0**, atrybucja „Źródło: Le Forem, CC BY-SA 4.0” (w opisie oferty i w panelu); share-alike dla publicznie udostępnianych treści pochodnych. Imiona i nazwiska osób fizycznych z nazwy pracodawcy usuwamy (RODO) |
| Kursy walut **NBP** | oficjalne API | – | – | – | tabela A codziennie | dane publiczne |

**Ważna obserwacja:** państwowe urzędy pracy (Szwecja, Norwegia) prawie nigdy nie podają kwot, bo płace wynikają z układów zbiorowych. **Konkretne stawki publikują agencje**, dlatego najwięcej dobrze płatnych ofert z kwotami pochodzi od Silverhand, Carrière International, AB Job Service, Gastamo i Eurokontakt. Z urzędów pracy bierzemy masę ofert i bazę pracodawców.

## Katalog pracodawców i agencji (kontakty)
- **Pracodawcy z ofert:** 909 firm, budowane automatycznie (nazwa, kraj, miasto, strona www, numer rejestrowy z NAV, branża, liczba ofert). **171 z firmowym kontaktem** (132 e-maile ogólne typu post@/jobb@, 115 telefonów), zbieranym ze stron firm z poszanowaniem robots.txt. Adresów imiennych nie zapisujemy. Panel: CRM → Pracodawcy.
- **Agencje w CRM:** 16 agencji do kontaktu telefonicznego, ze stroną, krajami i notatką. Panel: CRM → Agencje.

## Sprawdzone i odrzucone (dlaczego)
| Źródło | Powód |
|---|---|
| Grupy i strony na Facebooku, Instagram | regulamin zabrania automatycznego zbierania; ryzyko blokady i problemów prawnych (wykluczone w briefie) |
| LinkedIn, Indeed | regulaminy zabraniają scrapingu (wykluczone w briefie) |
| Agregatory (Jooble, praca-za-granica.net, gowork, aplikuj.pl, pracuj.pl, jober.pl, zarabiaj.pl) | kopiują cudze ogłoszenia, często nieaktualne; ryzyko prawne. Używamy ich tylko do **odkrywania agencji**, które dodajemy do CRM |
| Alfred.is (Islandia) | robots.txt zabrania korzystania z ich API |
| EURES (stary scraper z repo iceland-jobs) | wewnętrzny endpoint z podszywaniem się pod przeglądarkę; szukamy oficjalnego dostępu |
| Bundesagentur für Arbeit (Niemcy) | dostęp wymagałby podszywania się pod ich aplikację mobilną; podłączymy tylko oficjalną drogą |
| **Polish Workers** (polishworkers.pl) | **wyłączone 2026-11-29**: brak potwierdzenia wpisu do KRAZ, strona prowadzona przez osobę fizyczną, oferty mieszane (m.in. IT). Adapter gotowy; włączymy po weryfikacji telefonicznej |
| Covebo | większość ofert to praca w Polsce; wymaga filtra kraju |
| Eastgate Recruitment | API ma tylko oferty z 2022 r. |
| Teamtailor (system rekrutacyjny m.in. SalMar) | robots.txt zabrania pobierania (`Disallow: /`, `ai-input=no`); norweskich pracodawców mamy i tak przez NAV |
| PrismaWorx (KRAZ 23700) | oferty w API ostatnio aktualizowane 4–8 miesięcy temu, niepewna aktualność; zostaje w CRM |
| Adzuna API | wymaga licencji komercyjnej dla płatnej subskrypcji; zakaz kontaktu z pracodawcami z ich ofert (koliduje z CRM) |
| Personnel Service | praca w Polsce |
| Coop (CH, jobs.coop.ch, SuccessFactors) | 2926 ofert w mapie i robots.txt pozwala, ale strona oferty ma tylko tytuł i miejsce, bez opisu i stawki (sprawdzone 2026-12-14) |
| Inne strony kariery CH (sprawdzone 2026-12-14) | Galliker ok. 37 ofert, Hiltl 10, Kambly 14 – bez danych JobPosting; Post, Planzer, Bell, SV Group, Spar, Globus, Manor, Landi – brak mapy ofert albo zakaz w robots.txt. Dla Szwajcarii liczy się wniosek do SECO |
| Lapland Staff (Laponia) | zimowa rekrutacja zamknięta (1 oferta); adapter przed sezonem letnim (II–IV) |
| saisonjob.ch (CH) | sprawdzone 2026-12-15: robots.txt pozwala, ale tylko 14 ofert, głównie lokalne prace na część etatu, bez danych JobPosting – za mało, wracamy przed sezonem |
| Marvel, mk2job, ABCWork, JobPicker, Findworker, Swiss Recruiter, PolFach | brak publicznego feedu/API; dodani lub do dodania w CRM (kontakt telefoniczny, oferty mailem) |

## Co odblokuje kolejne kraje i więcej kwot (do załatwienia przez Ciebie)
1. ~~Adzuna~~: **odradzone (2026-11-29)**. Wg [warunków API](https://developer.adzuna.com/docs/terms_of_service) użycie w produkcie przynoszącym przychód wymaga osobnej licencji (plany są „personal and academic”, dla firm tylko 14-dniowa próba). Do tego zakaz kontaktowania się z firmami z ich ofert, co koliduje z CRM. Ewentualnie licencja komercyjna w przyszłości.
2. **Prywatny token NAV** (mail do nav.team.arbeidsplassen@nav.no): stabilny dostęp do Norwegii (publiczny token jest „do eksperymentów”).
3. **KRAZ** (wniosek do MRPiPS, instrukcja w SETUP): pełna lista legalnych agencji wysyłających za granicę, czyli baza do dzwonienia i źródło kolejnych agencji z feedami.
4. **CBOP / Zielona Linia** (oficjalna Centralna Baza Ofert Pracy MRPiPS, zawiera też oferty zagraniczne od zarejestrowanych agencji i EURES): poprosić Ministerstwo o oficjalny dostęp integracyjny do ofert. Publicznie udokumentowana jest tylko usługa „wydarzeń”, a z wewnętrznego API portalu nie korzystamy.
5. **Työmarkkinatori** (Finlandia, wniosek KEHA) i **job-room.ch** (Szwajcaria, dostęp dla partnerów SECO).
6. **Zgody agencji**: przy rozmowie telefonicznej potwierdzić zgodę na publikację ich ofert (Silverhand, AB Job Service, Eurokontakt). To naturalny pierwszy temat rozmowy partnerskiej.
