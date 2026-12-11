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
- Język tytułu rozpoznajemy bez LLM (`app/lang.py`: słowa funkcyjne opisu + lista obcych nazw stanowisk). Tłumaczy `python -m app translate` (Claude Sonnet 5.5, tylko tytuł, nic nie dopisuje). Kontrola dodaje błąd `no_pl_title`, więc klient nie zobaczy obcego tytułu.

### D13. „W skrócie” zamiast zdania z ogłoszenia na karcie oferty
- Klient widział zdanie z ogłoszenia, z którego wzięliśmy stawkę. Często było w obcym języku i wyrwane z kontekstu, więc nic mu nie mówiło. Teraz karta pokazuje bardzo krótkie podsumowanie całej oferty w języku strony (`jobs.summary_tr` = `{"src", "by", "at", "pl", …}`). Każda kolejna wersja językowa strony to nowy klucz.
- Pisze je `python -m app summarize` (Claude Sonnet 5.5): 1–2 zdania, tylko fakty z ogłoszenia, bez kwot (stawka jest osobno), bez danych osób i kontaktów. Odpowiedź z kwotą, e-mailem, telefonem albo linkiem odrzucamy. Zmiana tytułu lub opisu przy imporcie czyści podsumowanie, a `src` (skrót tytułu i opisu) pilnuje reszty.
- Zdanie ze stawką (`facts.salary_quote`) zostaje w silniku i w panelu jako dowód dla kontroli ofert. Klient go nie widzi.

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
