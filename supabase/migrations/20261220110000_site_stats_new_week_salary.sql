-- Spójne liczby na stronie: „nowe w tym tygodniu” liczy tylko oferty ze stawką w zł,
-- czyli tę samą pulę co „N ofert” w nagłówku i na przyciskach (wcześniej 955 nowych > 873 wszystkich).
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
         count(*) filter (where salary_min is not null
                            and coalesce(published_at, created_at) > now() - interval '7 days')
  from public.jobs where review_status = 'approved'
$$;
