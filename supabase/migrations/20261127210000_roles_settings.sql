-- 1) Role i dostęp: tylko adresy z allowlisty (app_users) widzą dane.
--    Wcześniej KAŻDY zalogowany (a magic link pozwala się zarejestrować każdemu)
--    mógł czytać całą bazę, a anon czytał wszystkie zatwierdzone oferty (płatna treść).
-- 2) Ustawienia edytowalne z telefonu: country_settings, content_templates.
-- 3) jobs.last_verified_at (data ostatniej weryfikacji oferty w źródle).

create table public.app_users (
  email text primary key check (email = lower(email)),
  role text not null check (role in ('owner', 'editor', 'viewer')),
  display_name text,
  created_at timestamptz not null default now()
);
alter table public.app_users enable row level security;

create or replace function public.app_role() returns text
language sql stable security definer set search_path = ''
as $$ select role from public.app_users where email = lower(coalesce(auth.jwt() ->> 'email', '')) $$;

create or replace function public.is_staff() returns boolean
language sql stable set search_path = ''
as $$ select public.app_role() is not null $$;

create or replace function public.can_edit() returns boolean
language sql stable set search_path = ''
as $$ select coalesce(public.app_role() in ('owner', 'editor'), false) $$;

create or replace function public.is_owner() returns boolean
language sql stable set search_path = ''
as $$ select coalesce(public.app_role() = 'owner', false) $$;

revoke execute on function public.app_role() from anon;

create policy "staff read self or owner reads all" on public.app_users for select to authenticated
  using (email = lower(auth.jwt() ->> 'email') or public.is_owner());
create policy "owner manages users" on public.app_users for all to authenticated
  using (public.is_owner()) with check (public.is_owner());

-- Nowe tabele ustawień
create table public.country_settings (
  country text primary key check (country ~ '^[A-Z]{2}$'),
  name_pl text not null,
  flag text not null,
  currency text not null,
  hours_per_week numeric not null,
  hours_assumption_note text,
  is_enabled boolean not null default true,
  updated_at timestamptz not null default now()
);
alter table public.country_settings enable row level security;

insert into public.country_settings (country, name_pl, flag, currency, hours_per_week, hours_assumption_note) values
  ('SE', 'Szwecja', '🇸🇪', 'SEK', 40, 'Założenie: pełny etat 40 h/tydz.'),
  ('NO', 'Norwegia', '🇳🇴', 'NOK', 37.5, 'Założenie: 37,5 h/tydz. (standard umów)'),
  ('FI', 'Finlandia', '🇫🇮', 'EUR', 37.5, 'Założenie: 37,5 h/tydz.'),
  ('DK', 'Dania', '🇩🇰', 'DKK', 37, 'Założenie: 37 h/tydz.'),
  ('IS', 'Islandia', '🇮🇸', 'ISK', 40, 'Założenie: 40 h/tydz. (sezonowo często więcej)'),
  ('CH', 'Szwajcaria', '🇨🇭', 'CHF', 42, 'Założenie: 42 h/tydz. (hotelarstwo L-GAV)'),
  ('AT', 'Austria', '🇦🇹', 'EUR', 40, 'Założenie: 40 h/tydz.'),
  ('DE', 'Niemcy', '🇩🇪', 'EUR', 40, 'Założenie: 40 h/tydz.'),
  ('NL', 'Holandia', '🇳🇱', 'EUR', 40, 'Założenie: 40 h/tydz.');

create table public.content_templates (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands(id),
  key text not null,
  body text not null,
  description text,
  updated_at timestamptz not null default now(),
  unique (brand_id, key)
);
alter table public.content_templates enable row level security;

insert into public.content_templates (brand_id, key, body, description)
select b.id, t.key, t.body, t.description from public.brands b,
  (values
    ('post_title', '{flag} {country} – {title} | {season} | {salary} | {accommodation} | {languages}', 'Tytuł posta z ofertą'),
    ('reel_hook', E'Poszukiwani pracownicy do: {title_short}\nWynagrodzenie około {salary_month}', 'Tekst na ekran w rolce (2 linijki)')
  ) as t(key, body, description)
where b.slug = 'pl';

alter table public.jobs add column if not exists last_verified_at timestamptz;

-- Wymiana polityk: zamiast "każdy zalogowany" -> staff czyta, owner/editor pisze.
drop policy if exists "Authenticated read sources" on public.sources;
drop policy if exists "Authenticated read employers" on public.employers;
drop policy if exists "Authenticated read raw_jobs" on public.raw_jobs;
drop policy if exists "Authenticated read ingest_runs" on public.ingest_runs;
drop policy if exists "Authenticated read agencies" on public.agencies;
drop policy if exists "Authenticated read outreach" on public.outreach;
drop policy if exists "Authenticated read content" on public.content_items;
drop policy if exists "Anon can read approved jobs" on public.jobs;
drop policy if exists "Authenticated users can read everything" on public.jobs;
drop policy if exists "Authenticated read job_source_links" on public.job_source_links;
drop policy if exists "Authenticated read fx_rates" on public.fx_rates;
drop policy if exists "Authenticated read brands" on public.brands;
drop policy if exists "Authenticated read thresholds" on public.brand_pay_thresholds;
drop policy if exists "Anon read translations approved" on public.job_translations;
drop policy if exists "Authenticated read translations" on public.job_translations;

do $$
declare t text;
begin
  -- tabele czytane przez staff; zapisy robi tylko silnik (service role omija RLS)
  foreach t in array array['raw_jobs', 'ingest_runs', 'job_source_links', 'fx_rates'] loop
    execute format('create policy "staff read" on public.%I for select to authenticated using (public.is_staff())', t);
  end loop;
  -- tabele edytowalne z panelu
  foreach t in array array['sources', 'employers', 'agencies', 'outreach', 'jobs', 'brands',
                           'brand_pay_thresholds', 'job_translations', 'content_items',
                           'country_settings', 'content_templates'] loop
    execute format('create policy "staff read" on public.%I for select to authenticated using (public.is_staff())', t);
    execute format('create policy "editor insert" on public.%I for insert to authenticated with check (public.can_edit())', t);
    execute format('create policy "editor update" on public.%I for update to authenticated using (public.can_edit()) with check (public.can_edit())', t);
    execute format('create policy "editor delete" on public.%I for delete to authenticated using (public.can_edit())', t);
  end loop;
end $$;

-- updated_at automatycznie
create or replace function public.touch_updated_at() returns trigger
language plpgsql set search_path = ''
as $$ begin new.updated_at = now(); return new; end $$;

do $$
declare t text;
begin
  foreach t in array array['sources', 'employers', 'agencies', 'jobs', 'brand_pay_thresholds',
                           'job_translations', 'country_settings', 'content_templates'] loop
    execute format('create trigger trg_touch_updated_at before update on public.%I for each row execute function public.touch_updated_at()', t);
  end loop;
end $$;
