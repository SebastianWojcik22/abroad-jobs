-- Szwajcaria: GAV Reinigungsbranche Deutschschweiz 2026–2029 (ogólnie obowiązujący wg Allpura, od 1.01.2026),
-- Anhang 5: UnterhaltsreinigerIn I = 21.40 CHF/h (od 2028: 21.95). Źródło: https://www.allpura.ch/pdf/GAV_2026-2029.pdf
insert into public.sector_min_wages (country, category, amount, currency, applies_to, valid_from, source_url) values
  ('CH', 'cleaning', 21.40, 'CHF', 'sprzątanie (Szwajcaria niemieckojęzyczna) – UnterhaltsreinigerIn I, najniższa stawka', '2026-01-01',
   'https://www.allpura.ch/pdf/GAV_2026-2029.pdf')
on conflict (country, category) do nothing;
