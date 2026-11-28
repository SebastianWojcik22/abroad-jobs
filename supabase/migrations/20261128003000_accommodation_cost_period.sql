-- Koszt zakwaterowania bywa podawany tygodniowo (NL: "€129/tydz.") – bez okresu kwota jest myląca.
alter table public.jobs add column if not exists accommodation_cost_period text
  check (accommodation_cost_period in ('day', 'week', 'month') or accommodation_cost_period is null);
