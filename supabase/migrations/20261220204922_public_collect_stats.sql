-- Skala zbierania na stronę sprzedażową: pracodawcy, od których zbieramy oferty (wszystkie statusy poza odrzuconymi).
-- Tylko agregat, bez danych pracodawców.
create or replace function public.public_collect_stats()
returns table (employers_seen bigint)
language sql stable security definer set search_path = ''
as $$
  select count(distinct coalesce(employer_id::text, lower(btrim(employer_name))))
           filter (where employer_id is not null or nullif(btrim(employer_name), '') is not null)
  from public.jobs where review_status <> 'rejected'
$$;
revoke all on function public.public_collect_stats() from public;
grant execute on function public.public_collect_stats() to anon, authenticated;
