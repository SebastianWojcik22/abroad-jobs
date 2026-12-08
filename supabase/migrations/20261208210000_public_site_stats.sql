-- Liczby na stronę sprzedażową: tylko agregaty z zatwierdzonych ofert (bez danych pracodawców).
create or replace function public.public_site_stats()
returns table (
  approved bigint, countries bigint, with_salary bigint, employers bigint,
  acc_included bigint, no_experience bigint, new_week bigint
)
language sql stable security definer set search_path = ''
as $$
  select count(*),
         count(distinct country),
         count(*) filter (where salary_min is not null),
         count(distinct coalesce(employer_id::text, lower(btrim(employer_name))))
           filter (where employer_id is not null or nullif(btrim(employer_name), '') is not null),
         count(*) filter (where accommodation = 'included'),
         count(*) filter (where experience_level = 'none'),
         count(*) filter (where coalesce(published_at, created_at) > now() - interval '7 days')
  from public.jobs where review_status = 'approved'
$$;
revoke all on function public.public_site_stats() from public;
grant execute on function public.public_site_stats() to anon, authenticated;

-- Liczba zatwierdzonych ofert na kraj (kolejność krajów w tekstach strony).
create or replace function public.public_country_counts()
returns table (country text, offers bigint)
language sql stable security definer set search_path = ''
as $$
  select country, count(*) from public.jobs where review_status = 'approved' group by country
$$;
revoke all on function public.public_country_counts() from public;
grant execute on function public.public_country_counts() to anon, authenticated;

-- Kolejność krajów na stronie sprzedażowej (marzenia: najpiękniejsze najpierw). Pusta = wg liczby ofert.
alter table public.country_settings add column if not exists showcase_rank smallint check (showcase_rank between 1 and 99);
update public.country_settings set showcase_rank = v.r
from (values ('CH', 1), ('NO', 2), ('IS', 3), ('AT', 4), ('FO', 5), ('NL', 6)) as v(c, r)
where country = v.c and showcase_rank is null;
