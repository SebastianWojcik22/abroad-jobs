-- Krótkie podsumowanie oferty w języku strony („W skrócie” na karcie oferty), generowane przez silnik
-- (engine/app/summary.py). Postać: {"src": skrót tytułu i opisu, "by", "at", "pl": "…", <kolejne języki>}.
-- Zastępuje pokazywanie klientowi zdania z ogłoszenia (facts.salary_quote zostaje tylko w panelu).
alter table public.jobs add column if not exists summary_tr jsonb;

comment on column public.jobs.summary_tr is
  'Krótkie podsumowanie oferty w językach strony: {"src","by","at","pl",...}; czyszczone, gdy zmieni się tytuł lub opis';
