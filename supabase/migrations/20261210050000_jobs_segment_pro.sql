-- Sekcja oferty: 'basic' = proste i fachowe prace (pierwszy widok strony), 'pro' = specjaliści (IT, inżynieria, biuro,
-- sprzedaż, zdrowie, kierownictwo) – osobna zakładka. Dla 'pro' category to branża specjalisty (it, engineering, office,
-- sales, health, management), a subcategory to specjalizacja IT (dev, data, devops, support, qa, security, product).
-- Wartości ustawia silnik (classify_segment) przy pobieraniu i przy przeliczaniu ocen.
alter table public.jobs add column if not exists segment text not null default 'basic'
  check (segment in ('basic', 'pro'));
alter table public.jobs add column if not exists subcategory text;
create index if not exists idx_jobs_segment on public.jobs (segment, category) where review_status = 'approved';

-- Zajawki na stronie sprzedażowej: tylko sekcja podstawowa (pierwszy widok = proste prace bez doświadczenia).
create or replace function public.public_teasers(max_rows int default 60)
returns table (
  id uuid, title text, country text, city text, salary_min numeric, salary_max numeric,
  salary_currency text, salary_period text, salary_type text, accommodation text,
  accommodation_cost numeric, accommodation_currency text, accommodation_cost_period text,
  published_at timestamptz, pay_score numeric, experience_level text, category text,
  min_wage_amount numeric, min_wage_currency text, min_wage_period text
)
language sql stable security definer set search_path = ''
as $$
  select j.id, j.title, j.country, j.city, j.salary_min, j.salary_max, j.salary_currency, j.salary_period,
         j.salary_type, j.accommodation, j.accommodation_cost, j.accommodation_currency,
         j.accommodation_cost_period, j.published_at, j.pay_score, j.experience_level, j.category,
         case when j.salary_min is null then w.amount end,
         case when j.salary_min is null then w.currency end,
         case when j.salary_min is null then w.period end
  from public.jobs j
  left join public.sector_min_wages w on w.country = j.country and w.category = j.category and w.is_active
  where j.review_status = 'approved' and j.segment = 'basic'
  order by case j.experience_level when 'none' then 0 when 'some' then 1 else 2 end,
           j.pay_score desc nulls last, j.published_at desc nulls last
  limit least(greatest(max_rows, 1), 200)
$$;

-- Branże na stronie sprzedażowej – tylko proste prace; specjaliści mają własny licznik.
create or replace function public.public_category_counts()
returns table (category text, offers bigint, acc_included bigint, no_experience bigint)
language sql stable security definer set search_path = ''
as $$
  select category, count(*),
         count(*) filter (where accommodation = 'included'),
         count(*) filter (where experience_level = 'none')
  from public.jobs where review_status = 'approved' and category is not null and segment = 'basic'
  group by category
$$;

create or replace function public.public_pro_counts()
returns table (category text, offers bigint, with_salary bigint)
language sql stable security definer set search_path = ''
as $$
  select category, count(*), count(*) filter (where salary_min is not null)
  from public.jobs where review_status = 'approved' and segment = 'pro' and category is not null
  group by category
$$;
revoke all on function public.public_pro_counts() from public;
grant execute on function public.public_pro_counts() to anon, authenticated;
