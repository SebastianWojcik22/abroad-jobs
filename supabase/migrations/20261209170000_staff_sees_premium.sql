-- Zespół (właściciel/edytor/podgląd) widzi strefę subskrybenta bez opłaty – żeby sprawdzić, co widzi klient.
create or replace function public.is_subscriber() returns boolean
language sql stable security definer set search_path = ''
as $$
  select public.is_staff() or exists (
    select 1 from public.subscribers s
    where s.email = lower(coalesce(auth.jwt() ->> 'email', ''))
      and s.status in ('active', 'trialing')
      and (s.current_period_end is null or s.current_period_end > now())
  )
$$;
revoke execute on function public.is_subscriber() from public, anon;
grant execute on function public.is_subscriber() to authenticated;
