-- Test RLS: obcy nie widzi nic, viewer czyta, owner edytuje, anon nic.
-- Uruchamiane w CI po migracjach (psql -v ON_ERROR_STOP=1).
grant usage on schema public to authenticated, anon;
grant select, insert, update, delete on all tables in schema public to authenticated, anon;
insert into app_users (email, role) values ('owner@example.com', 'owner'), ('view@example.com', 'viewer');
insert into review_runs (kind, stats) values ('auto', '{"checked": 1}');

create function pg_temp.assert(cond boolean, msg text) returns void language plpgsql as $$
begin if not cond then raise exception 'ASSERT FAILED: %', msg; end if; end $$;

select pg_temp.assert((select count(distinct country) from wage_estimates where country in ('NL', 'DE', 'DK', 'CA') and source_label <> '') = 4,
  'szacunki NL, DE, DK i CA ze źródłem');
select pg_temp.assert((select count(*) from country_settings where not is_europe) = 3, 'AU, NZ, CA poza Europą');

set role authenticated;
set request.jwt.claims = '{"email":"stranger@example.com"}';
select pg_temp.assert((select count(*) from sources) = 0, 'obcy nie widzi źródeł');
select pg_temp.assert((select count(*) from sector_min_wages) = 0, 'obcy nie widzi stawek minimalnych');
select pg_temp.assert((select count(*) from wage_estimates) = 0, 'obcy nie widzi szacunków płac');
select pg_temp.assert((select count(*) from review_runs) = 0, 'obcy nie widzi kontroli ofert');

set request.jwt.claims = '{"email":"VIEW@example.com"}';
select pg_temp.assert((select count(*) from sources) > 0, 'viewer widzi źródła');
update country_settings set hours_per_week = 1 where country = 'SE';
select pg_temp.assert((select hours_per_week from country_settings where country = 'SE') = 40, 'viewer nie edytuje');
select pg_temp.assert((select count(*) from review_runs) = 1, 'viewer widzi kontrole ofert');
update review_runs set stats = '{}';
select pg_temp.assert((select stats->>'checked' from review_runs) = '1', 'viewer nie edytuje kontroli ofert');

set request.jwt.claims = '{"email":"owner@example.com"}';
update country_settings set hours_per_week = 41 where country = 'SE';
select pg_temp.assert((select hours_per_week from country_settings where country = 'SE') = 41, 'owner edytuje');
update review_runs set stats = '{"checked": 2}';
select pg_temp.assert((select stats->>'checked' from review_runs) = '2', 'owner edytuje kontrole ofert');

reset role;
set role anon;
select pg_temp.assert((select count(*) from jobs) = 0, 'anon nie widzi ofert');
-- subskrybent: widzi tylko zatwierdzone oferty, nie widzi źródeł ani CRM
reset role;
insert into sources (slug, name, type) values ('t_src', 'T', 'api');
insert into jobs (dedup_hash, primary_source_id, title, employer_name, country, job_url, review_status)
select 'h1', id, 'Zatwierdzona', 'Firma', 'NL', 'https://x', 'approved' from sources where slug = 't_src';
insert into jobs (dedup_hash, primary_source_id, title, employer_name, country, job_url, review_status)
select 'h2', id, 'Do przejrzenia', 'Firma', 'NL', 'https://x', 'pending' from sources where slug = 't_src';
select pg_temp.assert((select count(distinct ref) from jobs where ref is not null) = 2, 'każda oferta ma własny numer ref');
insert into subscribers (email, status) values ('sub@example.com', 'active'), ('old@example.com', 'canceled');
insert into model_verdicts (job_id, model, experience, qualification) select id, 'm', 'none', 'none' from jobs where dedup_hash = 'h1';
insert into ai_usage (step, items, cost_pln) values ('localize', 10, 0.05);
grant execute on function public_teasers(int), public_stats(), public_site_stats(), public_country_counts(), public_category_counts(), public_pro_counts() to anon;
set role authenticated;
set request.jwt.claims = '{"email":"sub@example.com"}';
select pg_temp.assert((select count(*) from jobs) = 1, 'subskrybent widzi tylko zatwierdzone');
select pg_temp.assert((select count(*) from sources) = 0, 'subskrybent nie widzi źródeł');
select pg_temp.assert((select count(*) from agencies) = 0, 'subskrybent nie widzi CRM');
select pg_temp.assert((select count(*) from review_runs) = 0, 'subskrybent nie widzi kontroli ofert');
select pg_temp.assert((select count(*) from model_verdicts) = 0, 'subskrybent nie widzi testu modeli');
select pg_temp.assert((select count(*) from ai_budget) = 0, 'subskrybent nie widzi limitu AI');
select pg_temp.assert((select count(*) from ai_usage) = 0, 'subskrybent nie widzi kosztów AI');
select pg_temp.assert((select count(*) from sector_min_wages) > 0, 'subskrybent widzi stawki minimalne');
update sector_min_wages set amount = 1 where country = 'NO' and category = 'fish';
select pg_temp.assert((select min(amount) from sector_min_wages) > 1, 'subskrybent nie edytuje stawek minimalnych');
select pg_temp.assert((select count(*) from wage_estimates) > 0, 'subskrybent widzi szacunki płac');
update wage_estimates set median = 1, p25 = 1 where region = '' and occupation = '93';
select pg_temp.assert((select min(p25) from wage_estimates) > 1, 'subskrybent nie edytuje szacunków płac');
set request.jwt.claims = '{"email":"old@example.com"}';
select pg_temp.assert((select count(*) from jobs) = 0, 'wygasła subskrypcja nie widzi ofert');
select pg_temp.assert(not public.is_subscriber(), 'wygasła subskrypcja to nie subskrybent');
set request.jwt.claims = '{"email":"stranger@example.com"}';
select pg_temp.assert(not public.is_subscriber(), 'obcy to nie subskrybent');
set request.jwt.claims = '{"email":"view@example.com"}';
select pg_temp.assert(public.is_subscriber(), 'zespół widzi strefę subskrybenta');
select pg_temp.assert((select count(*) from model_verdicts) = 1, 'viewer widzi test modeli');
update model_verdicts set experience = 'required';
select pg_temp.assert((select experience from model_verdicts) = 'none', 'viewer nie edytuje testu modeli');
select pg_temp.assert((select count(*) from ai_usage) = 1, 'viewer widzi koszty AI');
update ai_budget set monthly_limit_pln = 1;
select pg_temp.assert((select monthly_limit_pln from ai_budget) = 50, 'viewer nie zmienia limitu AI');
set request.jwt.claims = '{"email":"owner@example.com"}';
update model_verdicts set experience = 'required';
select pg_temp.assert((select experience from model_verdicts) = 'required', 'owner edytuje test modeli');
update ai_budget set monthly_limit_pln = 60;
select pg_temp.assert((select monthly_limit_pln from ai_budget) = 60, 'owner zmienia limit AI');
reset role;
set role anon;
select pg_temp.assert((select count(*) from public_teasers(10)) = 1, 'anon widzi zajawki zatwierdzonych');
select pg_temp.assert((select approved from public_site_stats()) = 1 and (select employers from public_site_stats()) = 1, 'anon widzi liczby tylko z zatwierdzonych');
select pg_temp.assert((select sum(offers) from public_country_counts()) = 1, 'anon widzi liczby krajów tylko z zatwierdzonych');
select pg_temp.assert((select coalesce(sum(offers), 0) from public_category_counts()) <= 1, 'anon widzi branże tylko z zatwierdzonych');
select pg_temp.assert((select coalesce(sum(offers), 0) from public_pro_counts()) = 0, 'anon: brak zatwierdzonych specjalistów');
reset role;
update jobs set segment = 'pro', category = 'it' where dedup_hash = 'h1';
set role anon;
select pg_temp.assert((select count(*) from public_teasers(10)) = 0, 'zajawki pokazują tylko proste prace');
select pg_temp.assert((select sum(offers) from public_pro_counts()) = 1, 'licznik specjalistów z zatwierdzonych');
reset role;
update jobs set segment = 'basic', category = null where dedup_hash = 'h1';
set role anon;
select pg_temp.assert((select count(*) from jobs) = 0, 'anon nie widzi tabeli ofert');
select pg_temp.assert((select count(*) from sector_min_wages) = 0, 'anon nie widzi tabeli stawek minimalnych');
select pg_temp.assert((select count(*) from wage_estimates) = 0, 'anon nie widzi tabeli szacunków płac');
select pg_temp.assert((select count(*) from review_runs) = 0, 'anon nie widzi kontroli ofert');
select pg_temp.assert((select count(*) from model_verdicts) = 0, 'anon nie widzi testu modeli');
select pg_temp.assert((select count(*) from ai_usage) = 0, 'anon nie widzi kosztów AI');
reset role;
insert into fx_rates (rate_date, from_currency, to_currency, rate) values ('2026-01-02', 'EUR', 'PLN', 4.2) on conflict do nothing;
set role anon;
select pg_temp.assert((select count(*) from fx_rates) > 0, 'anon widzi kursy NBP');
select pg_temp.assert((select count(*) from country_settings) > 0, 'anon widzi włączone kraje');
update country_settings set hours_per_week = 1;
delete from fx_rates;
reset role;
select pg_temp.assert((select count(*) from fx_rates) > 0, 'anon nie usuwa kursów');
select pg_temp.assert((select min(hours_per_week) from country_settings) > 1, 'anon nie edytuje krajów');
set role anon;
reset role;
select 'RLS OK';
