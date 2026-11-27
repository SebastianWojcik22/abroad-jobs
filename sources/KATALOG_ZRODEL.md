# Katalog źródeł ofert: prosta praca dla zwykłego pracownika

Grupa docelowa to osoba bez specjalistycznych kwalifikacji, często bez znajomości lokalnego języka. Szuka pracy na produkcji, w magazynie, przy zbiorach, w hotelu, w kuchni, przy sprzątaniu, w przetwórni ryb albo w sezonie zimowym (Laponia, Alpy).

Stan: **pierwsze rozpoznanie (2026-11-27)** na podstawie wyszukiwania w sieci. Przy żadnym źródle nie sprawdziłem jeszcze regulaminu, `robots.txt` ani tego, czy ma feed lub API. To następny krok i dopiero od niego zależy, czy podłączamy źródło automatycznie, czy nawiązujemy współpracę (oferty mailem, Warstwa D).

Legenda „Jak podłączyć”:
- **ATS**: publiczny feed systemu rekrutacyjnego (najlepiej),
- **strona**: scraping strony z ofertami (po sprawdzeniu regulaminu),
- **partner**: kontakt telefoniczny, a oferty przychodzą mailem,
- **odkrywanie**: używamy tylko do znajdowania agencji i pracodawców, nie kopiujemy ofert.

## 1. Polskie agencje wysyłające do pracy za granicę (Warstwa C)
Pełną listę legalnych agencji da się pobrać z rejestru **KRAZ** (usługa „kierowanie do pracy za granicą”, Faza 3). Poniżej te, które pojawiają się najczęściej:

| Agencja | Kraje / branże | Strona | Jak podłączyć |
|---|---|---|---|
| AB Job Service Polska | NL (zbiory, kwiaty, magazyn, produkcja), praca bez języka | abpraca.pl | strona → partner |
| OTTO Work Force | NL, DE (produkcja, logistyka), najczęściej polecana w NL | otto-workforce.pl | sprawdzić ATS |
| Covebo | NL, DE | covebo.pl | sprawdzić ATS |
| Euro Personnel | NL praca sezonowa | europersonnel.pl | strona → partner |
| InJobs | NL (farmy, pakowanie, logistyka), zakwaterowanie przez agencję | injobs.com.pl | strona → partner |
| Jobzone (Szczecin) | NO, SE (fachowcy z praktyką, budowa) | jobzone.pl | strona → partner |
| praca4u.net | różne kraje, z zakwaterowaniem | praca4u.net | do sprawdzenia: agencja czy portal |
| Randstad, Tempo-Team, Gi Group, Silverhand, Mondi Polska | NL, DE (duże sieci) | – | sprawdzić ATS (duzi gracze często mają publiczne API/feed) |
| REKRUTERUS | NO budownictwo (270–320 NOK/h wg ogłoszeń) | – | partner |
| Pol-Konsulting | DE, NL, BE (zbiory) | – | partner |

⚠️ **Norwegia:** od 1.01.2024 każda agencja, która udostępnia pracowników w Norwegii (także zagraniczna), musi być zatwierdzona przez **Arbeidstilsynet**. Ten rejestr pozwoli automatycznie sprawdzać agencje i oznaczać oferty od niezatwierdzonych. To spora przewaga, jeśli chcemy wygrywać zaufaniem.

## 2. Pracodawcy sezonowi bezpośrednio (Warstwa B)

| Pracodawca / pośrednik | Kraj | Praca | Kanał rekrutacji | Jak podłączyć |
|---|---|---|---|---|
| Harriniva Hotels & Safaris (Muonio) | FI Laponia | kucharz, kelner, housekeeping, przewodnik; XI–IV; zakwaterowanie | ATS **Talentadore** (`ats.talentadore.com`), laura.fi, jobly.fi, rekrutuje Nordic Career | ATS (sprawdzić feed Talentadore) |
| Lapland Hotels & Safaris (Lapland Staff) | FI Laponia | hotele, restauracje, ośrodki narciarskie, safari | laplandstaff.fi/en/job-openings | strona/ATS |
| Nordic Career | FI Laponia | agencja rekrutująca do turystyki | – | partner |
| Santa Claus Reindeer (Rovaniemi) | FI | praca przy reniferach, sezon i dłużej | santaclausreindeer.fi/info/recruiting | strona (mało ofert, ale świetny materiał na rolki) |
| Farmy husky (np. Husky Dreams) | FI / SE Laponia | opieka nad psami, prowadzenie wypraw; zakwaterowanie + wyżywienie | strony własne | strona/partner. ⚠️ Odróżniać płatną pracę od wolontariatu (Workaway, Worldpackers), wolontariatu nie publikujemy |
| Przetwórnie ryb, Lofoty | NO | sezon dorsza (skrei) I–IV: filetowanie, solenie; zmiany 10–12 h | agencje i bezpośrednio | partner (lista zakładów do zbudowania) |
| FPS2004 ApS | DK | zbiory jabłek, szklarnie (róże, choinki) prawie cały rok | ogłoszenia w PL | partner |
| Hotele w Islandii (wieś, interior) | IS | recepcja, housekeeping, kuchnia; często zakwaterowanie | Alfred.is (największy portal IS), EURES | z repo iceland-jobs (po sprawdzeniu regulaminu Alfred.is) |

## 3. Portale branżowe z ofertami sezonowymi (do partnerstwa lub odkrywania)

| Portal | Kraj | Uwagi | Jak podłączyć |
|---|---|---|---|
| saisonjob.ch | CH | portal pracy sezonowej w hotelarstwie i turystyce, darmowy dla obu stron, oferty na zimę 2026/27 | sprawdzić regulamin, ewentualnie partner |
| adsjob.com | CH, AT, DE, Płd. Tyrol | agencja, oferty po rejestracji | partner |
| Alfred.is | IS | po angielsku, filtr „Summerjob” | sprawdzić regulamin/API |
| laura.fi, jobly.fi | FI | duże fińskie portale, zawierają oferty z Laponii | odkrywanie |

## 4. Agregatory i portale ogłoszeniowe: tylko do odkrywania, nie kopiujemy ofert
praca-skandynawia.pl, praca-za-granica.net, praca-norwegia24.pl, praca-produkcja24.pl, praca-holandia24.pl, globelus.pl, gowork.pl, zarabiaj.pl, pracadlapolakow.eu, Jooble, Indeed (wykluczony z założeń), layboard.com.
Dlaczego tylko odkrywanie: to konkurencja albo serwisy, które same zbierają ogłoszenia agencji. Kopiowanie ich treści jest ryzykowne prawnie, a często są nieaktualne (niespójne daty). Bierzemy z nich **nazwy agencji i pracodawców**, a oferty pobieramy u źródła.

## 5. Publiczne źródła z masą prostych ofert (już w planie)
- **Platsbanken / JobTech (SE)**: wbrew nazwie to nie „praca w IT”, tylko publiczny szwedzki urząd pracy. W próbce są m.in. sprzątacz w hotelu, kucharz sezonowy i przyjmowanie towaru. Filtrujemy po zawodach prostych i słowie „säsong”.
- **NAV (NO)**, **EURES** (oferty dla obywateli UE, szukamy oficjalnego dostępu), **Työmarkkinatori (FI)**, **Adzuna** (DE, AT, NL).

## Następne kroki
1. Dla każdej pozycji z sekcji 1–3 sprawdzić: regulamin, `robots.txt` i czy ma ATS (Teamtailor, Talentadore, Workable, Recman, Personio…) lub feed RSS/JSON. Wynik wpisać do `sources/README.md`.
2. Pobrać rejestr KRAZ (agencje kierujące za granicę) i rejestr zatwierdzonych agencji Arbeidstilsynet, żeby mieć pełną listę agencji zamiast wyrywkowej.
3. Zbudować listę „do dzwonienia” w CRM: agencje bez feedu → telefon → oferty mailem na `oferty@`.
4. Pierwsze adaptery: te z publicznym ATS (najmniej pracy, najbardziej legalne), potem JobTech z filtrem prostych zawodów.

## Źródła rozpoznania
- https://www.globelus.pl/oferty-pracy/norwegia
- https://praca-norwegia24.pl/
- https://jobzone.pl/
- https://praca-skandynawia.pl/oferty/szwecja-praca-z-zakwaterowaniem/
- https://zyciewnorwegii.pl/praca-w-norwegii-przez-agencje-pracy/
- https://praca-produkcja24.pl/oferty/norwegia/
- https://www.praca4u.net/
- https://praca-za-granica.net/norwegia/z-zakwaterowaniem/
- https://finanse.wp.pl/bija-sie-o-pracownikow-z-polski-w-sezonie-mozna-tu-zarobic-16-tys-zl-7280074293188608a
- https://www.gowork.pl/poradnik/17/wiadomosci/praca-przy-zbiorach-w-holandii-niemczech-i-danii-rekrutacje-ruszaja-ile-mozna-zarobic-w-2026/
- https://abpraca.pl/praca-sezonowa-w-holandii/
- https://injobs.com.pl/blog/praca-sezonowa-w-holandii-2026-farmy-pakowanie-logistyka/
- https://www.europersonnel.pl/praca-sezonowa
- https://polskawholandii.nl/artykuly/agencje-pracy-holandia/
- https://www.zarabiaj.pl/blog/jak-wybrac-sprawdzona-agencje-pracy-za-granica/
- https://www.timetax.pl/niemcy/ranking-top-10-agencji-pracy-w-niemczech/
- https://laplandwork.com/seasonal-work/
- https://www.santaclausreindeer.fi/info/recruiting/
- https://huskydreams.com/en/2831498/work-with-us
- https://ats.talentadore.com/apply/chef-harriniva-hotels-safaris-lapland/ZnWgdO
- https://laura.fi/en/avoimet-tyopaikat/harriniva-oy/chef-2-positions-harriniva-hotels-safaris-muonio/3834950/
- https://laplandstaff.fi/en/job-openings/
- https://traveltonorway.org/seasonal-work-in-lofoten/
- https://www.darbs-norvegija.lv/en/fish-factory
- https://www.udi.no/en/want-to-apply/work-immigration/seasonal-workers/
- https://hy.is/learn/summer-and-seasonal-jobs-in-iceland
- https://www.saisonjob.ch/
- https://www.adsjob.com/saison-jobs-schweiz.html
- https://www.aplikuj.pl/pracodawca/193101/fps2004-aps
- https://www.migrationsverket.se/en/you-want-to-apply/work/temporary-work-in-sweden/berry-pickers.html
