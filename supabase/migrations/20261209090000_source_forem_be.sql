-- Belgia: Le Forem (walloński urząd pracy) – otwarte dane na ODWB (Opendatasoft), licencja CC BY-SA 4.0.
-- https://www.odwb.be/explore/dataset/offres-d-emploi-forem/  (~24 tys. aktualnych ofert z całej Belgii, aktualizacja codziennie)
-- Jedno wywołanie dziennie (exports/json), tylko oferty z datefindiffusion >= dziś, proste zawody wg kodu DIMECO/ROME,
-- pełny etat, bez wyższego wykształcenia, bez umów studenckich/flexi/samozatrudnienia.
-- Zbiór nie ma stawek – salary_* zostają puste (nie dopisujemy). Imiona i nazwiska osób fizycznych z nazwy pracodawcy usuwamy.
-- max_jobs: limit zapisu (najpierw oferty prosto od pracodawców, potem agencje); edytowalny w bazie.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution, robots_ok, robots_checked_at)
values (
  'forem_be', 'Le Forem – oferty pracy (Belgia, otwarte dane)', 'api', 'BE', true,
  '{"adapter": "opendatasoft", "profile": "forem", "base_url": "https://www.odwb.be",
    "dataset": "offres-d-emploi-forem", "full_time_only": true, "max_jobs": 3000, "delay_s": 1}'::jsonb,
  'CC BY-SA 4.0', 'https://creativecommons.org/licenses/by-sa/4.0/deed.fr', 'Źródło: Le Forem, CC BY-SA 4.0',
  true, now()
)
on conflict (slug) do nothing;
