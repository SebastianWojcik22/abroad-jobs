# abroad-jobs

Silnik agregujący dobrze płatne oferty pracy za granicą. Oferty są tłumaczone na polski, mają kwoty w PLN i trafiają do mobilnego panelu do zatwierdzania. System generuje z nich posty dla subskrybentów i szkice rolek. Od pierwszego dnia jest wielojęzyczny i wielowalutowy: PL to pierwsza „marka”.

| Część | Technologia | Gdzie działa |
|---|---|---|
| `engine/` | Python 3.12 (httpx, pydantic, tenacity, psycopg) | GitHub Actions (cron + ręcznie) |
| `web/` | Next.js, mobile-first PWA | Vercel (produkcja + podgląd każdego PR) |
| `supabase/` | PostgreSQL + Auth + RLS | Supabase (`abroad-jobs`, eu-central-1) |

Plan i status: [`PLAN.md`](PLAN.md) · decyzje i audyt starych repo: [`DECISIONS.md`](DECISIONS.md) · źródła: [`sources/README.md`](sources/README.md) · prawo: [`LEGAL_NOTES.md`](LEGAL_NOTES.md) · konfiguracja: [`SETUP_PRZED_WYJAZDEM.md`](SETUP_PRZED_WYJAZDEM.md)

## 📱 Praca z telefonu

**Zgłoszenie poprawki:** w aplikacji Claude otwórz sesję Claude Code z tym repo i opisz zmianę („w liście ofert dodaj filtr po kraju”). Claude tworzy branch i pull request.

**Podgląd przed scaleniem:** w PR bot Vercel dodaje komentarz z linkiem *Preview*. Otwórz go na telefonie (zaloguj się tym samym mailem). CI musi być zielone (✅ `engine`, `web`, `migrations`).

**Scalenie:** aplikacja GitHub → PR → *Merge*. Merge do `main` oznacza:
- automatyczne wdrożenie panelu na Vercel,
- jeśli PR zawiera migracje: kopię zapasową bazy (artefakt w Actions, 30 dni), a potem `supabase db push`.

**Cofnięcie wdrożenia (rollback):**
- Panel: aplikacja/strona Vercel → projekt → *Deployments* → poprzednie wdrożenie → **Instant Rollback**.
- Kod: w GitHubie otwórz scalony PR → *Revert* → scal PR cofający.
- Baza: migracje piszemy wstecznie zgodnie. W razie awarii kopia z artefaktu `db-backup-<sha>` (przywracanie z Claude Code przez Supabase).

**Ręczne uruchomienie zadań:** aplikacja GitHub → *Actions* → *Zadania dzienne* → *Run workflow*. Od Fazy 1 będzie też przycisk w panelu.

**Raport i błędy źródeł:** zakładka *Źródła* w panelu (ostatnie pobranie, ostatni błąd). Raport dzienny pojawi się w Fazie 2.

## Uruchomienie od zera (lokalnie / w sesji Claude Code)

```bash
# silnik
cd engine
python3.12 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q && ruff check .
python -m app fx --dry-run      # kursy NBP bez zapisu
python -m app fx                # zapis do fx_rates (wymaga DATABASE_URL w .env)

# panel
cd ../web
cp .env.example .env.local      # uzupełnij klucz publishable
npm ci && npm run dev
```

Migracje testuje się na czystym Postgresie: `supabase/tests/00_auth_stub.sql` → `supabase/migrations/*.sql` → `supabase/tests/rls_test.sql` (tak samo robi CI).

## Czego potrzebuję od Ciebie

Pełna lista: [`SETUP_PRZED_WYJAZDEM.md`](SETUP_PRZED_WYJAZDEM.md). Najważniejsze:
1. Dostęp Claude do repo na GitHubie + sekrety (`DATABASE_URL`, `SUPABASE_DB_URL`).
2. Projekt Vercel z root `web/` i dwiema zmiennymi `NEXT_PUBLIC_*`.
3. Adresy przekierowań w Supabase Auth + Twój mail jako `owner`.
4. Klucze: Adzuna (Faza 1), Anthropic (Faza 2), token NAV (Faza 3), zgłoszenie do Työmarkkinatori (Faza 4), skrzynka `oferty@` (Faza 3).
