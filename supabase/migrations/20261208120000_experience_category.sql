-- Poziom doświadczenia i kategoria oferty (klasyfikacja w silniku) + zajawki: najpierw proste prace.
alter table public.jobs add column if not exists experience_level text
  check (experience_level in ('none', 'some', 'specialist') or experience_level is null);
alter table public.jobs add column if not exists category text;
create index if not exists idx_jobs_level_cat on public.jobs (experience_level, category) where review_status in ('pending', 'approved');

drop function if exists public.public_teasers(int);
create function public.public_teasers(max_rows int default 60)
returns table (
  id uuid, title text, country text, city text, salary_min numeric, salary_max numeric,
  salary_currency text, salary_period text, salary_type text, accommodation text,
  accommodation_cost numeric, accommodation_currency text, accommodation_cost_period text,
  published_at timestamptz, pay_score numeric, experience_level text, category text
)
language sql stable security definer set search_path = ''
as $$
  select j.id, j.title, j.country, j.city, j.salary_min, j.salary_max, j.salary_currency, j.salary_period,
         j.salary_type, j.accommodation, j.accommodation_cost, j.accommodation_currency,
         j.accommodation_cost_period, j.published_at, j.pay_score, j.experience_level, j.category
  from public.jobs j
  where j.review_status = 'approved'
  order by case j.experience_level when 'none' then 0 when 'some' then 1 else 2 end,
           j.pay_score desc nulls last, j.published_at desc nulls last
  limit least(greatest(max_rows, 1), 200)
$$;
grant execute on function public.public_teasers(int) to anon, authenticated;
