-- Spójne liczby na stronie sprzedażowej: wszystko liczone z jednej puli,
-- czyli oferty zatwierdzone z sekcji „Bez doświadczenia” (segment basic, bez specjalistycznych).
-- Dzięki temu „nowe w tym tygodniu” jest zawsze częścią głównej liczby ofert.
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
  from public.jobs where review_status = 'approved' and segment = 'basic'
$$;
