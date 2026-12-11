-- Kwota miesięczna w zł (z salary_min, najnowszy kurs NBP, godziny tygodniowo z country_settings) – ta sama,
-- którą klient widzi na karcie oferty. Kolejność „Najlepiej płatne” sortuje po niej (wcześniej po pay_score,
-- który ocenia stawkę względem progów kraju i dlatego 12 500 zł potrafiło być wyżej niż 14 000 zł).
-- Wartość ustawia silnik przy przeliczaniu ocen (score); tu jednorazowe wypełnienie.
alter table public.jobs add column if not exists monthly_pln numeric;
create index if not exists idx_jobs_monthly_pln on public.jobs (review_status, monthly_pln desc nulls last);

with fx as (
  select distinct on (from_currency) from_currency, rate
  from public.fx_rates where to_currency = 'PLN' order by from_currency, rate_date desc
)
update public.jobs j
set monthly_pln = round(
  case j.salary_period
    when 'hour' then j.salary_min * coalesce(c.hours_per_week, 40) * 52 / 12
    when 'day' then j.salary_min * (coalesce(c.hours_per_week, 40) / 8) * 52 / 12
    when 'week' then j.salary_min * 52 / 12
    when 'month' then j.salary_min
    when 'year' then j.salary_min / 12
  end * case when j.salary_currency = 'PLN' then 1 else fx.rate end, -2)
from public.jobs j2
left join public.country_settings c on c.country = j2.country
left join fx on fx.from_currency = j2.salary_currency
where j2.id = j.id and j.salary_min is not null and j.salary_period is not null
  and (j.salary_currency = 'PLN' or fx.rate is not null);

-- Zajawki na stronie sprzedażowej: najpierw bez doświadczenia, w poziomie wg kwoty w zł.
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
           j.monthly_pln desc nulls last, j.pay_score desc nulls last, j.published_at desc nulls last
  limit least(greatest(max_rows, 1), 200)
$$;
