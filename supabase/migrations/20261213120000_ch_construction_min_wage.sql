-- Budowa, Szwajcaria: LMV Bauhauptgewerbe 2026–2031, uchwała Rady Federalnej o powszechnej obowiązywalności
-- (BBl 2026 564, od 1.04.2026). Art. 37: klasa C (Bauarbeiter ohne Fachkenntnisse), najniższa strefa GRÜN:
-- 4747 CHF/mies. (ROT 4885, BLAU 4813). Odczyt z PDF SECO 2026-12-13.
insert into public.sector_min_wages (country, category, amount, currency, period, applies_to, valid_from, source_url) values
  ('CH', 'construction', 4747, 'CHF', 'month',
   'budowa (LMV Bauhauptgewerbe) – robotnik bez kwalifikacji (klasa C), najniższa strefa płacowa, pełny etat',
   '2026-04-01', 'https://www.seco.admin.ch/dam/de/sd-web/wBB4uFv3bkie/bauhauptgewerbe_wiederin_aend_05_03_2026_de.pdf')
on conflict (country, category) do nothing;
