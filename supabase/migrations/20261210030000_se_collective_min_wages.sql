-- Szwecja nie ma płacy minimalnej w ustawie: minima ustalają układy zbiorowe (kollektivavtal), które obejmują większość branży.
-- Pokazywane tylko przy ofertach bez stawki, z dopiskiem „minimalna stawka w branży (ustawa lub układ zbiorowy) – nie z ogłoszenia”.
-- Wszystkie kwoty: pełny etat, dorośli, brutto, odczyt z oryginalnych PDF 2026-12-10.
insert into public.sector_min_wages (country, category, amount, currency, period, applies_to, valid_from, source_url) values
  -- Serviceentreprenad (Almega – Fastighets/Seko) 2025–2027, § 4 mom 2: lägsta utgående månadslön od 22 lat, od 1.06.2026.
  ('SE', 'cleaning', 28805, 'SEK', 'month', 'sprzątanie (układ Serviceentreprenad) – najniższa pensja miesięczna od 22 lat',
   '2026-06-01', 'https://www.fastighets.se/4a3e04/contentassets/ca8262aa379b44f38673df7101b0dd45/kollektivavtal-serviceentreprenad-fastighets-seko-2025-2027-artnr-6044-2506.pdf'),
  -- Gröna Riksavtalet (Visita – HRF), lönegrupp 2: praca bez wymaganego przygotowania (szkolenie na miejscu), 2026.
  ('SE', 'hospitality', 26580, 'SEK', 'month', 'hotele i restauracje (Gröna Riksavtalet) – praca bez wymaganego przygotowania, od 20 lat',
   '2026-04-01', 'https://www.hrf.net/app/uploads/2026/04/HRF-folder20260420_himmel_uppslagsvis-NY.pdf'),
  -- Lageravtalet (Handels) 2025–2027, 6 kap. 1 §: nybörjare 0–6 mån, okres 1.04.2026–31.03.2027.
  ('SE', 'warehouse', 28683, 'SEK', 'month', 'magazyn (Lageravtalet) – osoba początkująca, pierwsze 6 miesięcy',
   '2026-04-01', 'https://www.in.se/globalassets/dokument/arbetsgivarguiden/publik/kollektivavtal/lageravtalet-2025-2027.pdf')
on conflict (country, category) do nothing;
