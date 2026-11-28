# Do zrobienia przed wyjazdem

Większość kroków da się zrobić w przeglądarce na telefonie. Kroki oznaczone 💻 są wygodniejsze na komputerze (długie formularze, kopiowanie haseł), ale nie wymagają instalowania niczego.

## 1. GitHub (konieczne, żeby cokolwiek działało)
- [ ] Podłącz GitHub do Claude: https://claude.ai/connect-github i zainstaluj aplikację **Claude GitHub App** z dostępem do repo `SebastianWojcik22/abroad-jobs`.
- [ ] (Opcjonalnie) Ochrona gałęzi `main`. W nowym GitHubie nie ma już zakładki „Branches”, jest **Settings → Rulesets**. **W prywatnym repo wymaga to GitHub Pro** (ok. 4 $/mies.); na darmowym planie GitHub pokaże „Upgrade to GitHub Pro”. Bez tego też jest bezpiecznie: merge robisz tylko Ty po zielonym CI, a Claude ma w `CLAUDE.md` zakaz scalania z czerwonym CI. Jeśli wykupisz Pro:
  Rulesets → *New ruleset* → *New branch ruleset* → nazwa `main`, Enforcement: **Active** → Target branches: *Add target* → **Include default branch** → zaznacz:
  - *Require a pull request before merging* (Required approvals: **0**, bo pracujesz sam i nie możesz zatwierdzić własnego PR),
  - *Require status checks to pass* → *Add checks*: `engine`, `web`, `migrations`,
  - *Block force pushes* → **Create**.
- [ ] Repo → Settings → Environments → utwórz `production` (z niego korzysta workflow migracji).
- [ ] Repo → Settings → Secrets and variables → Actions → dodaj:
  - `SUPABASE_DB_URL` i `DATABASE_URL`: Supabase → projekt `abroad-jobs` → **Connect** → *Session pooler* (podstaw hasło do bazy; jeśli go nie znasz: Settings → Database → Reset password) 💻
  - `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`: po rejestracji na developer.adzuna.com (Faza 1)
  - `ANTHROPIC_API_KEY`: console.anthropic.com (Faza 2)
- [ ] Zainstaluj aplikację **GitHub** na telefonie: przeglądanie PR, ręczne uruchamianie workflow (Actions → Run workflow), merge.

## 2. Vercel (panel pod publicznym adresem + podglądy PR)
- [ ] vercel.com → Add New → Project → importuj `abroad-jobs` → **Root Directory: `web`** → Framework: Next.js.
- [ ] Environment Variables (Production + Preview):
  - `NEXT_PUBLIC_SUPABASE_URL` = `https://ifxqwztkmxyrjtqrnlbn.supabase.co`
  - `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` = klucz *publishable* z Supabase → Settings → API Keys (zaczyna się od `sb_publishable_`)
- [ ] Po pierwszym wdrożeniu zapisz adres produkcyjny (np. `abroad-jobs-xxx.vercel.app`).
- [ ] Zainstaluj aplikację Vercel na telefonie (podglądy, **Instant Rollback**).

- [ ] (Opcjonalnie) **Przycisk „Pobierz oferty teraz” w panelu**: GitHub → Settings (Twojego konta) → Developer settings → Fine-grained tokens → Generate: repo `abroad-jobs`, uprawnienie **Actions: Read and write**. Vercel → projekt → Settings → Environment Variables → `GITHUB_DISPATCH_TOKEN` = token → Redeploy. Bez tego przycisk pokaże instrukcję, a pobieranie i tak działa codziennie samo.

## 3. Supabase Auth (logowanie)
- [ ] Authentication → URL Configuration:
  - **Site URL** = adres produkcyjny z Vercela
  - **Redirect URLs**: `https://<adres-produkcyjny>/**` oraz `https://*-<twoj-team-slug>.vercel.app/**` (podglądy PR)
- [ ] Dodaj siebie jako właściciela. Albo napisz mi w czacie, jakiego maila użyć, i zrobię to sam, albo wklej w SQL Editor:
  ```sql
  insert into public.app_users (email, role) values ('twoj@mail.pl', 'owner');
  ```
- [ ] (Opcjonalnie, po pierwszym zalogowaniu) Authentication → Sign In / Providers → wyłącz *Allow new users to sign up*. Nie jest to konieczne, bo konta spoza allowlisty i tak nic nie widzą.
- [ ] **Kod logowania w mailu** (żeby działało logowanie kodem, także w aplikacji na ekranie głównym): Supabase → Authentication → **Emails** → **Templates** → zakładka **Magic Link** → w treści (Message body) dopisz linię:
  ```html
  <p>Twój kod logowania: <strong>{{ .Token }}</strong></p>
  ```
  → **Save**. Link w mailu nadal działa.
- [ ] (Zalecane) **Własna poczta do wysyłki**: wbudowana poczta Supabase wysyła ok. 2 maile/godz. Darmowe konto Resend (resend.com) → API key → Supabase → Authentication → Emails → **SMTP Settings** → Enable custom SMTP (host `smtp.resend.com`, port `465`, user `resend`, hasło = API key). Wymaga domeny zweryfikowanej w Resend.

## 4. Konta i zgłoszenia zewnętrzne (trwają dni lub tygodnie, więc zacznij wcześnie)
- [ ] **Adzuna**: developer.adzuna.com → rejestracja → App ID + Key (Faza 1).
- [ ] **NAV (Norwegia)**: token do `pam-stilling-feed`, instrukcje na navikt.github.io/pam-stilling-feed (Faza 3).
- [ ] **Työmarkkinatori (Finlandia)**: zgłoszenie organizacji przez formularz KEHA i akceptacja warunków. 💻 Wymaga danych firmy.
- [ ] **KRAZ (rejestr agencji, bezpłatny)**: lista legalnych agencji kierujących do pracy za granicą, czyli baza CRM do dzwonienia. Da się zrobić z telefonu:
  1. Pobierz formularz „Warunki”: https://stor.praca.gov.pl/api/plik/informacja/warunki_udostepniania_informacji_kraz
  2. Wypełnij § 5 (dane podmiotu, jako osoba fizyczna wystarczy imię, nazwisko, adres i kontakt).
  3. Podpisz **profilem zaufanym**: gov.pl → „Podpisz dokument elektronicznie” (działa w telefonie z mObywatelem).
  4. Wyślij podpisany plik na **apikraz@praca.gov.pl** (temat np. „Wniosek o dostęp do API_KRAZ”), w załączniku instrukcja: https://stor.praca.gov.pl/api/plik/informacja/instrukcja_pobierania_kraz
  5. Klucz z odpowiedzi wpisz w GitHubie jako sekret **`KRAZ_API_KEY`**. Import ruszy w najbliższą niedzielę wieczorem (albo Actions → „Agencje z rejestru KRAZ” → Run workflow, między 17:00 a 7:00).
- [ ] **Anthropic API**: konto + karta + limit miesięczny wydatków (Faza 2).
- [ ] **Skrzynka `oferty@twojadomena`** z dostępem IMAP albo przekierowaniem na webhook (Faza 3). Wymaga domeny.
- [ ] Domena (opcjonalnie teraz): ładny adres panelu i strony publicznej + skrzynka mailowa.

## 5. Sprawdzenie, że wszystko działa (z telefonu)
- [ ] Otwórz adres produkcyjny → zaloguj się → widzisz 5 źródeł (zakładka Źródła) i 9 krajów (Ustawienia).
- [ ] Actions → *Zadania dzienne* → Run workflow → zielony → w Supabase tabela `fx_rates` ma kursy.
- [ ] Poproś Claude o drobną zmianę → pojawia się PR z linkiem podglądu Vercel → CI zielone → merge → produkcja się aktualizuje.
