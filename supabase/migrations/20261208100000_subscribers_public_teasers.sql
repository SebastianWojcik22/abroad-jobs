-- Sprzedaż dostępu: subskrybenci (zasilani przez webhook Stripe) + publiczne zajawki zatwierdzonych ofert.

create table public.subscribers (
  email text primary key check (email = lower(email)),
  status text not null default 'inactive' check (status in ('active', 'trialing', 'past_due', 'canceled', 'inactive')),
  stripe_customer_id text unique,
  stripe_subscription_id text unique,
  current_period_end timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.subscribers enable row level security;
create trigger trg_touch_updated_at before update on public.subscribers
  for each row execute function public.touch_updated_at();

create or replace function public.is_subscriber() returns boolean
language sql stable security definer set search_path = ''
as $$
  select exists (
    select 1 from public.subscribers s
    where s.email = lower(coalesce(auth.jwt() ->> 'email', ''))
      and s.status in ('active', 'trialing')
      and (s.current_period_end is null or s.current_period_end > now())
  )
$$;
revoke execute on function public.is_subscriber() from public, anon;
grant execute on function public.is_subscriber() to authenticated;

-- Subskrybent widzi swój wpis; staff widzi wszystkich; zapis tylko webhook (service role).
create policy "subscriber reads own" on public.subscribers for select to authenticated
  using (email = lower(auth.jwt() ->> 'email') or public.is_staff());

-- Subskrybent czyta TYLKO zatwierdzone oferty (pełne dane) i ich tłumaczenia.
create policy "subscriber reads approved jobs" on public.jobs for select to authenticated
  using (review_status = 'approved' and public.is_subscriber());
create policy "subscriber reads approved translations" on public.job_translations for select to authenticated
  using (public.is_subscriber() and exists (
    select 1 from public.jobs j where j.id = job_translations.job_id and j.review_status = 'approved'));

-- Publiczne zajawki: bez linku, pracodawcy i opisu. Dostępne dla każdego (strona sprzedażowa).
create or replace function public.public_teasers(max_rows int default 60)
returns table (
  id uuid, title text, country text, city text, salary_min numeric, salary_max numeric,
  salary_currency text, salary_period text, salary_type text, accommodation text,
  accommodation_cost numeric, accommodation_currency text, accommodation_cost_period text,
  published_at timestamptz, pay_score numeric
)
language sql stable security definer set search_path = ''
as $$
  select j.id, j.title, j.country, j.city, j.salary_min, j.salary_max, j.salary_currency, j.salary_period,
         j.salary_type, j.accommodation, j.accommodation_cost, j.accommodation_currency,
         j.accommodation_cost_period, j.published_at, j.pay_score
  from public.jobs j
  where j.review_status = 'approved'
  order by j.pay_score desc nulls last, j.published_at desc nulls last
  limit least(greatest(max_rows, 1), 200)
$$;
grant execute on function public.public_teasers(int) to anon, authenticated;

create or replace function public.public_stats()
returns table (approved bigint, countries bigint, with_salary bigint)
language sql stable security definer set search_path = ''
as $$
  select count(*), count(distinct country), count(*) filter (where salary_min is not null)
  from public.jobs where review_status = 'approved'
$$;
grant execute on function public.public_stats() to anon, authenticated;
