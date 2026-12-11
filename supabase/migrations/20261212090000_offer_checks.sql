-- Automatyczna kontrola ofert przed zatwierdzeniem + nocny przegląd losowych ofert.
-- Zasada: zatwierdzamy tylko oferty ze stawką z ogłoszenia, która przeszła kontrolę (silnik: python -m app review).

-- wynik ostatniej kontroli: {"ok": bool, "fails": ["no_salary", ...], "at": "..."} (kody tłumaczy panel)
alter table public.jobs add column if not exists check_result jsonb;
-- status ustawiony ręcznie w panelu: automat go nie zmienia (wyjątek: oferta zniknęła ze strony źródła)
alter table public.jobs add column if not exists review_manual boolean not null default false;

-- próg „podejrzanie wysoko” (zł/mies.): wyższa stawka idzie do ręcznego przejrzenia; edytowalny w panelu
alter table public.brand_pay_thresholds add column if not exists monthly_pln_max numeric;
alter table public.brand_pay_thresholds drop constraint if exists brand_pay_thresholds_max_check;
alter table public.brand_pay_thresholds
  add constraint brand_pay_thresholds_max_check check (monthly_pln_max is null or monthly_pln_max > monthly_pln_target);
update public.brand_pay_thresholds
set monthly_pln_max = round(monthly_pln_target * 3, -3)
where monthly_pln_max is null;

-- historia kontroli: 'auto' = codzienna kontrola przed zatwierdzeniem, 'spot' = nocny przegląd losowych ofert
create table if not exists public.review_runs (
  id uuid primary key default gen_random_uuid(),
  kind text not null check (kind in ('auto', 'spot')),
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  stats jsonb not null default '{}'::jsonb,   -- liczby: sprawdzone, zatwierdzone, cofnięte, ...
  items jsonb not null default '[]'::jsonb    -- oferty z problemem: [{"id", "title", "result"}]
);
create index if not exists idx_review_runs_kind on public.review_runs (kind, started_at desc);
alter table public.review_runs enable row level security;

drop policy if exists "staff read" on public.review_runs;
drop policy if exists "editor insert" on public.review_runs;
drop policy if exists "editor update" on public.review_runs;
drop policy if exists "editor delete" on public.review_runs;
create policy "staff read" on public.review_runs for select to authenticated using (public.is_staff());
create policy "editor insert" on public.review_runs for insert to authenticated with check (public.can_edit());
create policy "editor update" on public.review_runs for update to authenticated using (public.can_edit()) with check (public.can_edit());
create policy "editor delete" on public.review_runs for delete to authenticated using (public.can_edit());
