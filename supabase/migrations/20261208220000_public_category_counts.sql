-- Liczba zatwierdzonych ofert na branżę (sekcja „Wybierz, co chcesz robić” na stronie sprzedażowej).
create or replace function public.public_category_counts()
returns table (category text, offers bigint, acc_included bigint, no_experience bigint)
language sql stable security definer set search_path = ''
as $$
  select category, count(*),
         count(*) filter (where accommodation = 'included'),
         count(*) filter (where experience_level = 'none')
  from public.jobs where review_status = 'approved' and category is not null
  group by category
$$;
revoke all on function public.public_category_counts() from public;
grant execute on function public.public_category_counts() to anon, authenticated;
