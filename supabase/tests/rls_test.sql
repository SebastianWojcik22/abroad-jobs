-- Test RLS: obcy nie widzi nic, viewer czyta, owner edytuje, anon nic.
-- Uruchamiane w CI po migracjach (psql -v ON_ERROR_STOP=1).
grant usage on schema public to authenticated, anon;
grant select, insert, update, delete on all tables in schema public to authenticated, anon;
insert into app_users (email, role) values ('owner@example.com', 'owner'), ('view@example.com', 'viewer');

create function pg_temp.assert(cond boolean, msg text) returns void language plpgsql as $$
begin if not cond then raise exception 'ASSERT FAILED: %', msg; end if; end $$;

set role authenticated;
set request.jwt.claims = '{"email":"stranger@example.com"}';
select pg_temp.assert((select count(*) from sources) = 0, 'obcy nie widzi źródeł');

set request.jwt.claims = '{"email":"VIEW@example.com"}';
select pg_temp.assert((select count(*) from sources) > 0, 'viewer widzi źródła');
update country_settings set hours_per_week = 1 where country = 'SE';
select pg_temp.assert((select hours_per_week from country_settings where country = 'SE') = 40, 'viewer nie edytuje');

set request.jwt.claims = '{"email":"owner@example.com"}';
update country_settings set hours_per_week = 41 where country = 'SE';
select pg_temp.assert((select hours_per_week from country_settings where country = 'SE') = 41, 'owner edytuje');

reset role;
set role anon;
select pg_temp.assert((select count(*) from jobs) = 0, 'anon nie widzi ofert');
reset role;
select 'RLS OK';
