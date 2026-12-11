-- Polskie tytuły ofert z obcych źródeł: {"pl": "...", "src": "<tytuł źródłowy>", "by": "...", "at": "..."}.
-- Tłumaczenie obowiązuje tylko, gdy src = jobs.title (zmiana tytułu u źródła je unieważnia).
alter table public.jobs add column if not exists title_tr jsonb;

-- Zajawki na stronie sprzedażowej pokazują polski tytuł, gdy jest.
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
  select j.id,
         coalesce(case when j.title_tr ->> 'src' = j.title then j.title_tr ->> 'pl' end, j.title),
         j.country, j.city, j.salary_min, j.salary_max, j.salary_currency, j.salary_period,
         j.salary_type, j.accommodation, j.accommodation_cost, j.accommodation_currency,
         j.accommodation_cost_period, j.published_at, j.pay_score, j.experience_level, j.category,
         case when j.salary_min is null then w.amount end,
         case when j.salary_min is null then w.currency end,
         case when j.salary_min is null then w.period end
  from public.jobs j
  left join public.sector_min_wages w on w.country = j.country and w.category = j.category and w.is_active
  where j.review_status = 'approved' and j.segment = 'basic'
  order by case j.experience_level when 'none' then 0 when 'some' then 1 else 2 end,
           j.monthly_pln desc nulls last, j.pay_score desc nulls last, j.published_at desc nulls last
  limit least(greatest(max_rows, 1), 200)
$$;
