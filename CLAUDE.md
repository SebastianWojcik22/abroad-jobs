# abroad-jobs – instrukcje dla Claude Code

Właściciel pracuje **wyłącznie z telefonu**. Każda zmiana: branch → PR → podgląd Vercel → merge.

## Struktura
- `engine/` – Python 3.12, silnik (CLI: `python -m app <cmd>`). Testy: `cd engine && pytest -q`, lint: `ruff check . && ruff format --check .`
- `web/` – Next.js (App Router) panel admina, mobile-first PWA. `cd web && npm run lint && npm run typecheck && npm test && npm run build`
- `supabase/migrations/` – migracje SQL (nazwa `YYYYMMDDHHMMSS_opis.sql`). Test: patrz job `migrations` w `.github/workflows/ci.yml`.
- Dokumenty: `OUTREACH.md` (szablony maili do firm), `PLAN.md`, `DECISIONS.md`, `PROCES_OFERT.md` (droga oferty i warunki publikacji – aktualizuj przy zmianie kontroli), `sources/README.md`, `LEGAL_NOTES.md`, `SETUP_PRZED_WYJAZDEM.md`, `USLUGI.md` (mapa kont, domen, kluczy – bez wartości kluczy).

## Twarde zasady
- Nigdy nie scalaj PR z czerwonym CI. Nigdy sekretów w repo.
- Nowa usługa / konto / klucz / zmienna środowiskowa = wpis w `USLUGI.md` w tym samym PR.
- LLM nie dopisuje stawek/zakwaterowania/wymagań, których nie ma w źródle (null + „brak informacji”). Wyjątek z decyzji właściciela (DECISIONS D17): przy ofercie bez stawki LLM może wybrać **grupę zawodu z zamkniętej listy**, a kwota pochodzi wyłącznie z oficjalnej statystyki (`wage_estimates`) i jest oznaczona jako szacunek.
- Liczby w treściach marketingowych tylko z istniejącej oferty (`content_items.job_id`).
- Nie scrapujemy LinkedIn/Indeed/Facebook/Instagram ani portali, których regulamin tego zabrania.
- Kraje, progi, szablony – w bazie (edytowalne z panelu), nie w kodzie. Teksty UI w `web/locales/<locale>/`.
- Nowa tabela = RLS włączone + polityki `is_staff()` / `can_edit()` + rozszerzenie `supabase/tests/rls_test.sql`.
- Panel projektuj najpierw pod 375–430 px: karty, duże przyciski, dolna nawigacja.
