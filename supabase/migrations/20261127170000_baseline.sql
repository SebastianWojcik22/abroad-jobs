-- Baseline: schemat utworzony ręcznie w Supabase 2026-11-27 (projekt abroad-jobs).
-- Ten plik odtwarza go 1:1 w czystej bazie (np. branch / lokalny dev).
-- Na produkcji jest oznaczony jako już zastosowany (supabase_migrations.schema_migrations).

create extension if not exists pgcrypto;

create table public.sources (
  id uuid not null default gen_random_uuid() primary key,
  slug text not null unique,
  name text not null,
  type text not null check (type in ('api','rss','ats','html','email')),
  country text,
  is_enabled boolean not null default true,
  config jsonb not null default '{}'::jsonb,
  license text,
  license_url text,
  attribution text,
  robots_ok boolean,
  robots_checked_at timestamptz,
  last_fetched_at timestamptz,
  last_error text,
  fetch_interval_hours integer not null default 24,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.raw_jobs (
  id uuid not null default gen_random_uuid() primary key,
  source_id uuid not null references public.sources(id),
  external_id text,
  content_hash text not null,
  payload jsonb not null,
  fetched_at timestamptz not null default now(),
  processed boolean not null default false,
  processed_at timestamptz,
  unique (source_id, content_hash)
);

create table public.ingest_runs (
  id uuid not null default gen_random_uuid() primary key,
  trigger text not null check (trigger in ('cron','manual','webhook')),
  sources_run text[] not null default '{}',
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  total_fetched integer,
  new_raw integer,
  jobs_created integer,
  jobs_updated integer,
  duplicates integer,
  errors jsonb,
  llm_tokens_used integer,
  llm_cost_usd numeric(10,6),
  status text check (status in ('running','success','partial','failed'))
);

create table public.employers (
  id uuid not null default gen_random_uuid() primary key,
  name text not null,
  country text not null,
  region text,
  city text,
  website_url text,
  careers_url text,
  ats_type text,
  ats_slug text,
  industry text,
  is_seasonal boolean not null default false,
  season_type text check (season_type in ('summer','winter','year_round') or season_type is null),
  notes text,
  source_id uuid references public.sources(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.agencies (
  id uuid not null default gen_random_uuid() primary key,
  kraz_id text unique,
  wpz_id text unique,
  name text not null,
  legal_form text,
  nip text,
  regon text,
  address text,
  city text,
  country text not null default 'PL',
  target_countries text[] not null default '{}',
  phone text,
  email text,
  website_url text,
  offers_url text,
  partnership_status text not null default 'new'
    check (partnership_status in ('new','contacted','interested','partner','declined','inactive')),
  contact_preference text check (contact_preference in ('phone','email','both') or contact_preference is null),
  last_contacted_at timestamptz,
  next_followup_at timestamptz,
  outreach_notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.outreach (
  id uuid not null default gen_random_uuid() primary key,
  agency_id uuid references public.agencies(id),
  employer_id uuid references public.employers(id),
  channel text not null check (channel in ('phone','email','whatsapp','other')),
  direction text not null check (direction in ('outbound','inbound')),
  summary text not null,
  next_step text,
  reminder_at timestamptz,
  created_at timestamptz not null default now(),
  constraint outreach_check check (agency_id is not null or employer_id is not null)
);

create table public.jobs (
  id uuid not null default gen_random_uuid() primary key,
  dedup_hash text not null unique,
  primary_source_id uuid not null references public.sources(id),
  raw_job_id uuid references public.raw_jobs(id),
  title text not null,
  description text,
  employer_id uuid references public.employers(id),
  employer_name text not null,
  agency_id uuid references public.agencies(id),
  country text not null,
  region text,
  city text,
  industry text,
  contract_type text check (contract_type in ('full_time','part_time','temporary','seasonal','internship','other') or contract_type is null),
  seasonality text check (seasonality in ('summer','winter','year_round','unknown') or seasonality is null),
  start_date date,
  end_date date,
  application_deadline date,
  published_at timestamptz,
  salary_min numeric,
  salary_max numeric,
  salary_currency text,
  salary_period text check (salary_period in ('hour','day','week','month','year') or salary_period is null),
  salary_type text check (salary_type in ('gross','net','unknown') or salary_type is null),
  salary_raw_text text,
  accommodation text default 'unknown' check (accommodation in ('included','paid','not_included','unknown')),
  accommodation_cost numeric,
  accommodation_currency text,
  meals_included boolean,
  languages_required jsonb,
  experience_years_min integer,
  drivers_license text[],
  pay_score numeric check (pay_score >= 0 and pay_score <= 1),
  quality_score numeric check (quality_score >= 0 and quality_score <= 1),
  review_status text not null default 'pending' check (review_status in ('pending','approved','rejected','expired')),
  reviewed_at timestamptz,
  job_url text not null,
  apply_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  expires_at timestamptz
);

create table public.job_source_links (
  job_id uuid not null references public.jobs(id) on delete cascade,
  source_id uuid not null references public.sources(id),
  external_id text,
  source_url text,
  seen_at timestamptz not null default now(),
  primary key (job_id, source_id)
);

create table public.fx_rates (
  id uuid not null default gen_random_uuid() primary key,
  rate_date date not null,
  from_currency text not null,
  to_currency text not null,
  rate numeric not null,
  source text not null default 'NBP',
  fetched_at timestamptz not null default now(),
  unique (rate_date, from_currency, to_currency)
);

create table public.brands (
  id uuid not null default gen_random_uuid() primary key,
  slug text not null unique,
  name text not null,
  language text not null,
  target_currency text not null default 'PLN',
  is_active boolean not null default true,
  ig_handle text,
  tiktok_handle text,
  herohero_url text,
  created_at timestamptz not null default now()
);

create table public.brand_pay_thresholds (
  id uuid not null default gen_random_uuid() primary key,
  brand_id uuid not null references public.brands(id),
  country text not null,
  monthly_pln_min numeric not null,
  monthly_pln_target numeric not null,
  accommodation_bonus numeric not null default 1500,
  meals_bonus numeric not null default 500,
  updated_at timestamptz not null default now(),
  unique (brand_id, country)
);

create table public.job_translations (
  id uuid not null default gen_random_uuid() primary key,
  job_id uuid not null references public.jobs(id) on delete cascade,
  brand_id uuid not null references public.brands(id),
  title text not null,
  summary text not null,
  description text,
  salary_display text,
  salary_pln_min numeric,
  salary_pln_max numeric,
  salary_pln_period text,
  fx_rate_id uuid references public.fx_rates(id),
  post_text text,
  reel_hook text,
  reel_description text,
  reel_hashtags text[],
  reel_broll_suggestions text,
  prompt_hash text,
  model_used text,
  tokens_used integer,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (job_id, brand_id)
);

create table public.content_items (
  id uuid not null default gen_random_uuid() primary key,
  brand_id uuid not null references public.brands(id),
  job_id uuid not null references public.jobs(id),
  translation_id uuid references public.job_translations(id),
  type text not null check (type in ('subscriber_post','reel_script','daily_digest')),
  content text not null,
  publish_status text not null default 'draft' check (publish_status in ('draft','ready','published','archived')),
  published_at timestamptz,
  platform text,
  created_at timestamptz not null default now()
);

create index idx_employers_country on public.employers (country);
create index idx_employers_ats on public.employers (ats_type, ats_slug) where ats_type is not null;
create index idx_raw_jobs_source_unprocessed on public.raw_jobs (source_id) where processed = false;
create index idx_raw_jobs_fetched on public.raw_jobs (fetched_at desc);
create index idx_agencies_status on public.agencies (partnership_status);
create index idx_agencies_followup on public.agencies (next_followup_at) where next_followup_at is not null;
create index idx_content_brand_status on public.content_items (brand_id, publish_status);
create index idx_jobs_country on public.jobs (country);
create index idx_jobs_status on public.jobs (review_status);
create index idx_jobs_pay_score on public.jobs (pay_score desc) where review_status = 'approved';
create index idx_jobs_published on public.jobs (published_at desc);
create index idx_jobs_expires on public.jobs (expires_at) where expires_at is not null;
create index idx_fx_rates_lookup on public.fx_rates (from_currency, to_currency, rate_date desc);
create index idx_translations_brand on public.job_translations (brand_id);
create index idx_translations_job on public.job_translations (job_id);

alter table public.sources enable row level security;
alter table public.raw_jobs enable row level security;
alter table public.ingest_runs enable row level security;
alter table public.employers enable row level security;
alter table public.agencies enable row level security;
alter table public.outreach enable row level security;
alter table public.jobs enable row level security;
alter table public.job_source_links enable row level security;
alter table public.fx_rates enable row level security;
alter table public.brands enable row level security;
alter table public.brand_pay_thresholds enable row level security;
alter table public.job_translations enable row level security;
alter table public.content_items enable row level security;

create policy "Authenticated read sources" on public.sources for select to authenticated using (true);
create policy "Authenticated read employers" on public.employers for select to authenticated using (true);
create policy "Authenticated read raw_jobs" on public.raw_jobs for select to authenticated using (true);
create policy "Authenticated read ingest_runs" on public.ingest_runs for select to authenticated using (true);
create policy "Authenticated read agencies" on public.agencies for select to authenticated using (true);
create policy "Authenticated read outreach" on public.outreach for select to authenticated using (true);
create policy "Authenticated read content" on public.content_items for select to authenticated using (true);
create policy "Anon can read approved jobs" on public.jobs for select to anon using (review_status = 'approved');
create policy "Authenticated users can read everything" on public.jobs for select to authenticated using (true);
create policy "Authenticated read job_source_links" on public.job_source_links for select to authenticated using (true);
create policy "Authenticated read fx_rates" on public.fx_rates for select to authenticated using (true);
create policy "Authenticated read brands" on public.brands for select to authenticated using (true);
create policy "Authenticated read thresholds" on public.brand_pay_thresholds for select to authenticated using (true);
create policy "Anon read translations approved" on public.job_translations for select to anon
  using (exists (select 1 from public.jobs where jobs.id = job_translations.job_id and jobs.review_status = 'approved'));
create policy "Authenticated read translations" on public.job_translations for select to authenticated using (true);

-- Seed (identyczny z produkcją)
insert into public.brands (slug, name, language, target_currency) values ('pl', 'Praca za Granicą PL', 'pl', 'PLN');

insert into public.brand_pay_thresholds (brand_id, country, monthly_pln_min, monthly_pln_target)
select b.id, t.country, t.min, t.target from public.brands b,
  (values ('SE',7000,12000),('NO',8000,14000),('FI',6500,11000),('DK',7500,13000),('IS',7000,12000),
          ('CH',10000,18000),('AT',6500,11000),('DE',6000,10000),('NL',6500,11000),('*',5000,9000))
  as t(country, min, target)
where b.slug = 'pl';

insert into public.sources (slug, name, type, country, config, license, license_url, attribution) values
  ('jobtech_se', 'JobTech JobSearch (Szwecja)', 'api', 'SE', '{"base_url":"https://jobsearch.api.jobtechdev.se","batch_size":100}', 'CC0 1.0', 'https://creativecommons.org/publicdomain/zero/1.0/', 'Oferty z Arbetsförmedlingen (CC0)'),
  ('adzuna_no', 'Adzuna (Norwegia)', 'api', 'NO', '{"batch_size":50,"country_code":"no"}', 'Commercial-Adzuna', 'https://developer.adzuna.com/terms', 'Powered by Adzuna'),
  ('adzuna_de', 'Adzuna (Niemcy)', 'api', 'DE', '{"batch_size":50,"country_code":"de"}', 'Commercial-Adzuna', 'https://developer.adzuna.com/terms', 'Powered by Adzuna'),
  ('adzuna_at', 'Adzuna (Austria)', 'api', 'AT', '{"batch_size":50,"country_code":"at"}', 'Commercial-Adzuna', 'https://developer.adzuna.com/terms', 'Powered by Adzuna'),
  ('iceland_stub', 'Iceland JobSearcher (stub)', 'api', 'IS', '{"stub":true}', null, null, null);
