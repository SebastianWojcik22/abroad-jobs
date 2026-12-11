# PLAN

Status: ✅ zrobione · 🟡 w toku · ⏳ czeka na Ciebie · ⬜ do zrobienia

## Faza 0 – audyt, plan, infrastruktura ✅
- ✅ Audyt `iceland-jobs` i `jobhunter3` → `DECISIONS.md` (sekcja „Audyt”)
- ✅ Schemat Supabase przejęty jako migracja bazowa, dodane role/allowlista, ustawienia krajów, szablony (zastosowane na produkcji)
- ✅ Szkielet silnika (Python): interfejs źródeł, rejestr adapterów, CLI, kursy NBP + przeliczanie, testy
- ✅ Szkielet panelu (Next.js): logowanie magic link, ekran „Brak dostępu”, dolna nawigacja, PWA, listy: oferty / źródła / ustawienia
- ✅ CI: testy + lint silnika, lint/typecheck/test/build panelu, migracje na czystym Postgresie + test RLS
- ✅ CD: `deploy-db.yml` (kopia zapasowa → `supabase db push`), `daily.yml` (cron + ręczne uruchomienie)
- ✅ GitHub, Vercel (abroad-jobs.vercel.app + podglądy PR), sekrety, właściciel w `app_users`

**Gotowe, gdy:** pusty panel z logowaniem działa pod publicznym adresem na telefonie, a PR automatycznie dostaje link do podglądu.
**Test:** otwierasz adres produkcyjny na telefonie → logujesz się linkiem z maila → widzisz 5 źródeł i 9 krajów. Otwierasz testowy PR → bot Vercel dodaje link podglądu → CI zielone.

## Faza 1 – fundament danych + mobilny panel 🟡 (stan 2026-11-28)
Zrobione:
- ✅ Uniwersalny adapter WordPress (`wp_rest`) + pierwsza agencja **AB Job Service (NL)**: 31 ofert ze stawką, miastem, startem i zakwaterowaniem
- ✅ Pipeline `ingest` (raw → jobs → linki → raport), idempotentny, izolacja błędów; codziennie w GitHub Actions
- ✅ Kursy NBP, kwoty w PLN w panelu; `pay_score` / `quality_score` bez LLM
- ✅ Panel: zatwierdzanie (zakładki, filtr kraju, sortowanie po płacy), szczegóły oferty, Źródła (włącz/wyłącz, raport, „Pobierz teraz”), Ustawienia (godziny i progi per kraj), Treści (posty + szkice rolek, Kopiuj), CRM (dzwonienie, notatki, przypomnienia)
- ✅ Logowanie kodem z maila; importer KRAZ (czeka na klucz)
Do zrobienia:
1. Adapter **JobTech** (SE): przed kodem dokumentacja + warunki → `sources/README.md`. Fixtures z prawdziwych odpowiedzi.
2. Adapter **Adzuna** (DE, AT, NL, CH*): stub z komunikatem, dopóki nie ma klucza. *CH: sprawdzić, czy jest obsługiwana.
3. **Islandia**: przegląd regulaminów i `robots.txt` 5 portali z `iceland-jobs`, a potem port tych dozwolonych (najpierw te z feedem/API).
4. `ingest`: zapis `raw_jobs` (hash, idempotentnie), `ingest_runs`, błąd jednego źródła nie zatrzymuje reszty.
5. Normalizacja `raw_jobs → jobs` (pola strukturalne z API, bez LLM), `job_source_links`.
6. Deduplikacja: dokładny hash + dopasowanie przybliżone (pracodawca + tytuł + miasto + daty).
7. PLN w panelu (kursy z `fx_rates`, „ok.” + data kursu).
8. Panel: karta oferty (oryginał), zatwierdź/odrzuć (duże przyciski + gest), filtry, przycisk „Pobierz teraz” (GitHub `workflow_dispatch`), włączanie/wyłączanie źródeł, edycja godzin i progów.
9. Wygasanie ofert (termin minął / zniknęła ze źródła).

**Gotowe, gdy:** oferty z 3 źródeł pobierają się same codziennie, a Ty przeglądasz i zatwierdzasz je na telefonie, z kwotami w PLN, bez duplikatów.
**Test:** testy jednostkowe (parsowanie, dedup, waluty), testy integracyjne na fixtures (bez prawdziwego API w CI), ręcznie: `Run workflow` → nowe oferty w panelu.

## Faza 2 – AI i treści ⬜
Ekstrakcja brakujących pól (Haiku 5.5, JSON + walidacja pydantic + ponowienie), tłumaczenie PL i opis oferty z kontrolą (Haiku 5.5 – koszt, D14), cache po hashu treści, licznik tokenów i kosztu, `pay_score` (progi per marka i kraj, bonus za zakwaterowanie i wyżywienie) i `quality_score` (port wzorców z `iceland-jobs`), szablon tytułu, paczka dzienna (kategorie jak u konkurencji, kopiowanie jednym kliknięciem), generator rolek (zawsze z `job_id`), raport dzienny.
**Gotowe, gdy:** rano dostajesz stronę z 20–50 gotowymi postami po polsku i 3–5 szkicami rolek.
**Test:** testy promptów na zapisanych ofertach (golden files), test „model nie dopisuje danych” (pole nieobecne w źródle → `null`), test kosztu.

## Faza 3 – agencje i pracodawcy ⬜
KRAZ API (+ WPZ), wzbogacanie www (port `discovery/` z `iceland-jobs`), adaptery ATS (Teamtailor, Workable, Recman, Personio, Greenhouse, Lever), import CSV z telefonu, CRM (lista do dzwonienia, `tel:`, szybka notatka, przypomnienie), skrzynka `oferty@` (IMAP/webhook → PDF/DOCX → LLM → kolejka), NAV po otrzymaniu tokena.
**Gotowe, gdy:** masz listę agencji wysyłających za granicę ze statusami kontaktu, a oferta wysłana mailem przez agencję pojawia się w panelu.

## Faza 4 – produkt dla klienta ⬜
Publiczna strona mobile-first z zajawkami (widok z ograniczonymi kolumnami), płatny dostęp (Stripe lub Herohero), Finlandia (Työmarkkinatori po akceptacji), druga marka/język.
