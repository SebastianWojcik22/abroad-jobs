-- Liczby na stronę sprzedażową: pula = wszystkie zatwierdzone oferty (subskrybent widzi wszystkie),
-- z podziałem: bez doświadczenia, z doświadczeniem (basic/some) i specjalistyczne (pro).
-- „new_week” liczy wszystkie nowe, więc zgadza się z główną liczbą.
drop function if exists public.public_site_stats();
create function public.public_site_stats()
returns table (
  approved bigint, countries bigint, with_salary bigint, employers bigint,
  acc_included bigint, no_experience bigint, new_week bigint, basic_some bigint, pro bigint
)
language sql stable security definer set search_path = ''
as $$
  select count(*),
         count(distinct country),
         count(*) filter (where salary_min is not null),
         count(distinct coalesce(employer_id::text, lower(btrim(employer_name))))
           filter (where employer_id is not null or nullif(btrim(employer_name), '') is not null),
         count(*) filter (where accommodation = 'included'),
         count(*) filter (where segment = 'basic' and experience_level = 'none'),
         count(*) filter (where coalesce(published_at, created_at) > now() - interval '7 days'),
         count(*) filter (where segment = 'basic' and experience_level <> 'none'),
         count(*) filter (where segment = 'pro')
  from public.jobs where review_status = 'approved'
$$;
revoke all on function public.public_site_stats() from public;
grant execute on function public.public_site_stats() to anon, authenticated;
