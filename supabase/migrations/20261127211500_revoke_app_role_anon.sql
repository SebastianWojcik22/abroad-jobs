-- app_role() zwraca tylko rolę zalogowanego pytającego; anon nie ma po co jej wołać.
revoke execute on function public.app_role() from public, anon;
grant execute on function public.app_role() to authenticated;
