-- Limit wydatków na AI (DECISIONS D23, 21.12.2026): 50 zł miesięcznie z VAT, w złotówkach.
-- ai_budget: jeden wiersz ustawień (edytowalny z panelu / Supabase), ai_usage: koszt każdego kroku AI.
-- Silnik przed krokiem płatnym liczy, ile ofert zmieści się w dzisiejszej części limitu; reszta czeka
-- (najlepsze idą pierwsze). Niewydane złotówki przechodzą na kolejne dni miesiąca.
create table if not exists public.ai_budget (
  id smallint primary key default 1 check (id = 1),
  monthly_limit_pln numeric(10, 2) not null default 50,
  vat_rate numeric(4, 3) not null default 0.23,          -- VAT doliczany do faktury Anthropic
  usd_per_mtok_in numeric(8, 4) not null default 0.10,   -- cennik Haiku 5.5 (21.12.2026)
  usd_per_mtok_out numeric(8, 4) not null default 0.50,
  batch_discount numeric(4, 3) not null default 0.5,     -- Batch API = połowa ceny
  use_batch boolean not null default true,
  apply_votes boolean not null default false,          -- etykiety wg głosowania 2 z 3 (D23); włącza właściciel po raporcie
  updated_at timestamptz not null default now()
);
insert into public.ai_budget (id) values (1) on conflict (id) do nothing;

create table if not exists public.ai_usage (
  id bigserial primary key,
  at timestamptz not null default now(),
  step text not null,                                    -- translate, occupation, localize, judge…
  model text not null default '',
  batch boolean not null default false,
  requests integer not null default 0,
  items integer not null default 0,                      -- ile ofert obsłużył krok
  input_tokens bigint not null default 0,
  output_tokens bigint not null default 0,
  cost_usd numeric(10, 5) not null default 0,            -- bez VAT
  cost_pln numeric(10, 4) not null default 0             -- z VAT, po kursie NBP z dnia
);
create index if not exists idx_ai_usage_at on public.ai_usage (at);

alter table public.ai_budget enable row level security;
alter table public.ai_usage enable row level security;

drop policy if exists "staff read" on public.ai_budget;
drop policy if exists "editor update" on public.ai_budget;
create policy "staff read" on public.ai_budget for select to authenticated using (public.is_staff());
create policy "editor update" on public.ai_budget for update to authenticated using (public.can_edit()) with check (public.can_edit());

drop policy if exists "staff read" on public.ai_usage;
drop policy if exists "editor insert" on public.ai_usage;
drop policy if exists "editor delete" on public.ai_usage;
create policy "staff read" on public.ai_usage for select to authenticated using (public.is_staff());
create policy "editor insert" on public.ai_usage for insert to authenticated with check (public.can_edit());
create policy "editor delete" on public.ai_usage for delete to authenticated using (public.can_edit());
