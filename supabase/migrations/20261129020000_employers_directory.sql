-- Katalog pracodawców budowany automatycznie z ofert (tylko dane firmowe).
alter table public.employers add column if not exists org_number text;
alter table public.employers add column if not exists first_seen_at timestamptz not null default now();
alter table public.employers add column if not exists last_seen_at timestamptz not null default now();
create unique index if not exists employers_country_name_uniq on public.employers (country, lower(name));
create index if not exists idx_jobs_employer on public.jobs (employer_id);
-- Norwegia: oficjalny feed NAV (bez klucza: publiczny token; docelowo prywatny token NAV_API_TOKEN)
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution) values (
  'nav_no', 'NAV – oficjalne oferty (Norwegia)', 'api', 'NO', true,
  '{"adapter": "nav", "days_back": 3, "max_pages": 30, "max_details": 3000, "delay_s": 0.2}'::jsonb,
  'NAV API – warunki użytkowania (bezpłatne)', 'https://arbeidsplassen.nav.no/vilkar-api', 'Źródło: NAV / arbeidsplassen.no'
) on conflict (slug) do nothing;
