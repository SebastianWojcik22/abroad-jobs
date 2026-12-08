-- Oficjalne minimalne stawki w branżach (np. Norwegia: allmenngjorte minstelønnssatser, Arbeidstilsynet).
-- Pokazywane przy ofertach BEZ stawki, zawsze z dopiskiem "minimalna stawka ustawowa w branży, nie z ogłoszenia".
-- Nie trafiają do jobs.salary_* (zasada: nie dopisujemy stawek, których nie ma w ogłoszeniu). Edytowalne z panelu/bazy.
create table public.sector_min_wages (
  id uuid primary key default gen_random_uuid(),
  country text not null,
  category text not null,             -- jak jobs.category (fish, construction, cleaning, harvest, hospitality, transport, ...)
  amount numeric(10,2) not null check (amount > 0),
  currency text not null,
  period text not null default 'hour' check (period in ('hour', 'month')),
  applies_to text not null,           -- dla kogo ta stawka (np. "pracownik produkcji, najniższa stawka")
  valid_from date not null,
  source_url text not null,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (country, category)
);
alter table public.sector_min_wages enable row level security;
create trigger touch_sector_min_wages before update on public.sector_min_wages
  for each row execute function public.touch_updated_at();

create policy "staff read" on public.sector_min_wages for select to authenticated using (public.is_staff());
create policy "subscriber read" on public.sector_min_wages for select to authenticated using (public.is_subscriber());
create policy "editor insert" on public.sector_min_wages for insert to authenticated with check (public.can_edit());
create policy "editor update" on public.sector_min_wages for update to authenticated using (public.can_edit()) with check (public.can_edit());
create policy "editor delete" on public.sector_min_wages for delete to authenticated using (public.can_edit());

-- Norwegia, stawki z https://www.arbeidstilsynet.no/en/pay-and-engagement-of-employees/pay-and-minimum-rates-of-pay/minimum-wage/
-- (odczyt 2026-12-08). Najniższa stawka dla dorosłych bez kwalifikacji/doświadczenia.
insert into public.sector_min_wages (country, category, amount, currency, applies_to, valid_from, source_url) values
  ('NO', 'fish', 236.09, 'NOK', 'przetwórstwo ryb – pracownik produkcji (najniższa stawka)', '2026-11-06',
   'https://www.arbeidstilsynet.no/en/pay-and-engagement-of-employees/pay-and-minimum-rates-of-pay/minimum-wage/#fish-processing'),
  ('NO', 'construction', 250.63, 'NOK', 'budowa – pracownik bez kwalifikacji i doświadczenia w branży', '2026-11-06',
   'https://www.arbeidstilsynet.no/en/pay-and-engagement-of-employees/pay-and-minimum-rates-of-pay/minimum-wage/#construction'),
  ('NO', 'cleaning', 247.29, 'NOK', 'sprzątanie – pracownik powyżej 18 lat', '2026-11-06',
   'https://www.arbeidstilsynet.no/en/pay-and-engagement-of-employees/pay-and-minimum-rates-of-pay/minimum-wage/#cleaning'),
  ('NO', 'harvest', 162.90, 'NOK', 'rolnictwo/ogrodnictwo – pracownik sezonowy, początkujący', '2025-06-15',
   'https://www.arbeidstilsynet.no/en/pay-and-engagement-of-employees/pay-and-minimum-rates-of-pay/minimum-wage/#agriculture-and-horticulture'),
  ('NO', 'hospitality', 215.29, 'NOK', 'hotele i restauracje – stawka startowa (pow. 20 lat lub 4 mies. doświadczenia)', '2026-11-06',
   'https://www.arbeidstilsynet.no/en/pay-and-engagement-of-employees/pay-and-minimum-rates-of-pay/minimum-wage/#hospitality'),
  ('NO', 'transport', 244.50, 'NOK', 'transport towarów – kierowca pojazdu pow. 2,5 t', '2026-11-06',
   'https://www.arbeidstilsynet.no/en/pay-and-engagement-of-employees/pay-and-minimum-rates-of-pay/minimum-wage/#freight-transport')
on conflict (country, category) do nothing;

-- Zajawki: dokładamy minimalną stawkę branżową (tylko gdy oferta nie ma własnej stawki).
drop function if exists public.public_teasers(int);
create function public.public_teasers(max_rows int default 60)
returns table (
  id uuid, title text, country text, city text, salary_min numeric, salary_max numeric,
  salary_currency text, salary_period text, salary_type text, accommodation text,
  accommodation_cost numeric, accommodation_currency text, accommodation_cost_period text,
  published_at timestamptz, pay_score numeric, experience_level text, category text,
  min_wage_amount numeric, min_wage_currency text, min_wage_period text
)
language sql stable security definer set search_path = ''
as $$
  select j.id, j.title, j.country, j.city, j.salary_min, j.salary_max, j.salary_currency, j.salary_period,
         j.salary_type, j.accommodation, j.accommodation_cost, j.accommodation_currency,
         j.accommodation_cost_period, j.published_at, j.pay_score, j.experience_level, j.category,
         case when j.salary_min is null then w.amount end,
         case when j.salary_min is null then w.currency end,
         case when j.salary_min is null then w.period end
  from public.jobs j
  left join public.sector_min_wages w on w.country = j.country and w.category = j.category and w.is_active
  where j.review_status = 'approved'
  order by case j.experience_level when 'none' then 0 when 'some' then 1 else 2 end,
           j.pay_score desc nulls last, j.published_at desc nulls last
  limit least(greatest(max_rows, 1), 200)
$$;
grant execute on function public.public_teasers(int) to anon, authenticated;
