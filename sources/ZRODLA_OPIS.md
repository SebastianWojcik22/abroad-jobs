# Skąd są oferty: opis źródeł

Stan bazy: **{{STAN}}**. Liczby uzupełnione po pobraniu danych 2026-11-29.

## Jak to działa w skrócie
- Codziennie rano (GitHub Actions) system pobiera oferty ze wszystkich włączonych źródeł, czyści je, przelicza stawki na PLN (kurs NBP) i ocenia (płaca, jakość).
- Bierzemy tylko **pracę za granicą** (oferty w Polsce są odrzucane) i tylko **proste zawody** (produkcja, magazyn, budowa, sprzątanie, gastronomia, rolnictwo, przetwórstwo ryb, transport). Wyjątkiem są agencje, które same wybierają oferty.
- **Nie zgadujemy**: brak stawki w ogłoszeniu oznacza „stawka do ustalenia”, brak informacji o zakwaterowaniu oznacza „brak informacji”.
- **RODO**: nie zapisujemy imion, maili ani telefonów rekruterów. Z opisów usuwamy adresy e-mail i numery telefonów, a kontakt jest w linku do oryginału. W katalogu pracodawców są tylko dane firm.
- Każda oferta ma link do oryginału, nazwę źródła, datę znalezienia i datę ostatniej weryfikacji.

## Źródła aktywne

| Źródło | Rodzaj | Kraje | Ofert w bazie | Ze stawką | Jak pobieramy | Uwagi prawne |
|---|---|---|---|---|---|---|
| **Silverhand** (silverhand.eu) | agencja zatrudnienia | DE, NL, AT, NO, BE, IS, DK, CH | {{silverhand_eu}} | {{silverhand_eu_pay}} | publiczne REST API WordPressa (wersja PL), pola: kraj, miasto, **pracodawca**, stawka, zakwaterowanie, aktywność | robots.txt bez zakazów; dane rekruterów pomijane; zapytać o zgodę przy rozmowie partnerskiej |
| **Polish Workers** (polishworkers.pl) | agencja zatrudnienia | IE, NO, SE, CH, DE, NL, AT, DK, FI, FR, IS, BE | {{polishworkers_eu}} | {{polishworkers_eu_pay}} | REST API WordPressa, tylko wpisy z ostatnich 120 dni, stawki z tytułów (np. „4,200–4,800 CHF/month”) | robots.txt blokuje tylko panel; oferty z UK i z Polski odrzucane |
| **AB Job Service** (abpraca.pl) | agencja zatrudnienia | NL | {{ab_job_service_nl}} | {{ab_job_service_nl_pay}} | REST API WordPressa + strona oferty (pola Lokalizacja/Stawka/Start), koszt zakwaterowania z opisu | robots.txt bez zakazów |
| **Eurokontakt Serwis** (eurokontaktserwis.pl) | agencja zatrudnienia | DE, FR, BE | {{eurokontakt_eu}} | {{eurokontakt_eu_pay}} | REST API WordPressa (`oferty_pracy`) | robots.txt bez zakazów |
| **NAV**, norweski urząd pracy | oficjalne API państwowe | NO | {{nav_no}} | {{nav_no_pay}} | oficjalny feed NAV (pam-stilling-feed), proste zawody wg kodu STYRK08 (51, 6, 7, 8, 9), nieaktywne ogłoszenia automatycznie wygaszane | bezpłatne, [warunki NAV](https://arbeidsplassen.nav.no/vilkar-api); teraz publiczny token, **docelowo prywatny token (mail do NAV)** |
| **Platsbanken / JobTech**, szwedzki urząd pracy | oficjalne API państwowe | SE | {{jobtech_se}} | {{jobtech_se_pay}} | JobSearch API, 16 prostych zawodów | CC0 wg briefu (domena z warunkami niedostępna z serwera, do potwierdzenia) |
| Kursy walut **NBP** | oficjalne API | – | – | – | tabela A codziennie | dane publiczne |

**Ważna obserwacja:** państwowe urzędy pracy (Szwecja, Norwegia) prawie nigdy nie podają kwot, bo płace wynikają z układów zbiorowych. **Konkretne stawki publikują agencje**, dlatego najwięcej dobrze płatnych ofert z kwotami pochodzi od Silverhand, Polish Workers, AB Job Service i Eurokontakt. Z urzędów pracy bierzemy masę ofert i bazę pracodawców.

## Katalog pracodawców i agencji (kontakty)
- **Pracodawcy z ofert:** {{employers}} firm, budowane automatycznie (nazwa, kraj, miasto, strona www, numer rejestrowy z NAV, branża, liczba ofert). Panel: CRM → Pracodawcy.
- **Agencje w CRM:** {{agencies}} agencji do kontaktu telefonicznego, ze stroną, krajami i notatką. Panel: CRM → Agencje.

## Sprawdzone i odrzucone (dlaczego)
| Źródło | Powód |
|---|---|
| Grupy i strony na Facebooku, Instagram | regulamin zabrania automatycznego zbierania; ryzyko blokady i problemów prawnych (wykluczone w briefie) |
| LinkedIn, Indeed | regulaminy zabraniają scrapingu (wykluczone w briefie) |
| Agregatory (Jooble, praca-za-granica.net, gowork, aplikuj.pl, pracuj.pl, jober.pl, zarabiaj.pl) | kopiują cudze ogłoszenia, często nieaktualne; ryzyko prawne. Używamy ich tylko do **odkrywania agencji**, które dodajemy do CRM |
| Alfred.is (Islandia) | robots.txt zabrania korzystania z ich API |
| EURES (stary scraper z repo iceland-jobs) | wewnętrzny endpoint z podszywaniem się pod przeglądarkę; szukamy oficjalnego dostępu |
| Bundesagentur für Arbeit (Niemcy) | dostęp wymagałby podszywania się pod ich aplikację mobilną; podłączymy tylko oficjalną drogą |
| Covebo | większość ofert to praca w Polsce; wymaga filtra kraju |
| Eastgate Recruitment | API ma tylko oferty z 2022 r. |
| Personnel Service | praca w Polsce |
| Lapland Staff (Laponia) | zimowa rekrutacja zamknięta (1 oferta); adapter przed sezonem letnim (II–IV) |
| Marvel, mk2job, ABCWork, JobPicker, Findworker, Swiss Recruiter, PolFach | brak publicznego feedu/API; dodani lub do dodania w CRM (kontakt telefoniczny, oferty mailem) |

## Co odblokuje kolejne kraje i więcej kwot (do załatwienia przez Ciebie)
1. **Adzuna** (darmowy klucz, developer.adzuna.com): DE, AT, NL, BE, CH, FR, często ze stawkami. Największy pojedynczy zastrzyk ofert z kwotami.
2. **Prywatny token NAV** (mail do nav.team.arbeidsplassen@nav.no): stabilny dostęp do Norwegii (publiczny token jest „do eksperymentów”).
3. **KRAZ** (wniosek do MRPiPS, instrukcja w SETUP): pełna lista legalnych agencji wysyłających za granicę, czyli baza do dzwonienia i źródło kolejnych agencji z feedami.
4. **Työmarkkinatori** (Finlandia, wniosek KEHA) i **job-room.ch** (Szwajcaria, dostęp dla partnerów SECO).
5. **Zgody agencji**: przy rozmowie telefonicznej potwierdzić zgodę na publikację ich ofert (Silverhand, Polish Workers, AB Job Service, Eurokontakt). To naturalny pierwszy temat rozmowy partnerskiej.
