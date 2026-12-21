-- Test modeli (21.12.2026): werdykty różnych modeli AI (doświadczenie, kwalifikacje, kraj pracy, stawka)
-- na stałym zestawie 400 ofert (strona + czekające na weryfikację).
-- Silnik: python -m app judge (zapis), python -m app judge-compare (porównanie). Nic nie zmienia ofert ani strony.
create table if not exists public.model_verdicts (
  job_id uuid not null references public.jobs (id) on delete cascade,
  model text not null,                       -- np. claude-haiku-5-5, gemma4:27b
  stratum text not null default '',          -- grupa zestawu testowego (np. strona_bez_dosw, czeka_specjalista)
  experience text not null check (experience in ('required', 'preferred', 'none')),
  qualification text not null check (qualification in ('required', 'preferred', 'none')),
  simple_job boolean not null default false,
  quote text not null default '',            -- dosłowny cytat z ogłoszenia (dowód werdyktu)
  quote_ok boolean not null default false,   -- czy cytat naprawdę stoi w ogłoszeniu (sprawdza kod)
  work_country text not null default '',     -- kraj pracy według modelu (ISO-2), porównywany z jobs.country
  pay_stated boolean not null default false, -- czy ogłoszenie podaje kwotę wynagrodzenia (według modelu)
  created_at timestamptz not null default now(),
  primary key (job_id, model)
);
create index if not exists idx_model_verdicts_model on public.model_verdicts (model);
alter table public.model_verdicts enable row level security;

drop policy if exists "staff read" on public.model_verdicts;
drop policy if exists "editor insert" on public.model_verdicts;
drop policy if exists "editor update" on public.model_verdicts;
drop policy if exists "editor delete" on public.model_verdicts;
create policy "staff read" on public.model_verdicts for select to authenticated using (public.is_staff());
create policy "editor insert" on public.model_verdicts for insert to authenticated with check (public.can_edit());
create policy "editor update" on public.model_verdicts for update to authenticated using (public.can_edit()) with check (public.can_edit());
create policy "editor delete" on public.model_verdicts for delete to authenticated using (public.can_edit());
