# Źródła ofert: dokumentacja, licencje, status

Zasada: **przed każdą integracją** czytam aktualną dokumentację i warunki, wpisuję link tutaj i dopiero potem piszę kod.
Kolumna „Zweryfikowane” mówi, czy dokumentację faktycznie sprawdzono w trakcie implementacji. „Nie” oznacza, że to założenie z briefu.

| Źródło | Kraj | Dokumentacja | Licencja / warunki | Klucz | Status | Zweryfikowane |
|---|---|---|---|---|---|---|
| NBP – kursy walut (tabela A) | – | https://api.nbp.pl/ | dane publiczne | nie | ✅ działa (`python -m app fx`) | tak, 2026-11-27 (odpowiedź zapisana w `engine/tests/fixtures/nbp_table_a.json`) |
| Arbetsförmedlingen JobTech JobSearch | SE | https://jobsearch.api.jobtechdev.se | CC0 (wg briefu) | nie | ⬜ Faza 1 | nie |
| Adzuna | DE, AT, NL, CH?, NO | https://developer.adzuna.com | komercyjne warunki, atrybucja „Powered by Adzuna”, limity darmowego planu | tak (App ID + Key) | ⬜ Faza 1 (stub bez klucza) | nie |
| NAV pam-stilling-feed | NO | https://navikt.github.io/pam-stilling-feed | warunki API NAV; bez ofert z Finn.no | tak (JWT) | ⬜ Faza 3 | nie |
| Työmarkkinatori | FI | (formularz KEHA) | wymaga akceptacji warunków; stare API wygasa 05/2027, integrujemy się tylko z nowym | tak | ⬜ Faza 4 | nie |
| Jobnet | DK | do zbadania | ? | ? | 🔍 do zbadania | nie |
| job-room.ch | CH | do zbadania | ? | ? | 🔍 do zbadania | nie |
| KRAZ (rejestr agencji) | PL | `storapi.praca.gov.pl/api_kraz`, instrukcja na dane.gov.pl | dane publiczne | ? | ⬜ Faza 3 | nie |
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
