-- Kolejni pracodawcy z publicznym Recruitee Careers API (robots.txt bez zakazów, sprawdzone 2026-12-10).
-- Hanos (hurtownia gastronomiczna, NL/BE), Bidfood (dystrybucja żywności, NL), FEBO (gastronomia, NL), Geodis (logistyka).
-- Eden Hotels pominięte: ta sama lista ofert co Leonardo Hotels (duplikaty).
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution, robots_ok, robots_checked_at)
values
  ('recruitee_hanos', 'HANOS (NL, BE) – Recruitee', 'api', 'NL', true,
   '{"adapter": "recruitee", "company": "hanos", "employer": "HANOS", "countries": ["NL","BE"], "max_jobs": 300, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Recruitee Careers API)', 'https://docs.recruitee.com/reference/offers', 'Oferta pracodawcy: HANOS', true, now()),
  ('recruitee_bidfood', 'Bidfood (NL) – Recruitee', 'api', 'NL', true,
   '{"adapter": "recruitee", "company": "bidfood", "employer": "Bidfood", "countries": ["NL","BE"], "max_jobs": 200, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Recruitee Careers API)', 'https://docs.recruitee.com/reference/offers', 'Oferta pracodawcy: Bidfood', true, now()),
  ('recruitee_febo', 'FEBO (NL) – Recruitee', 'api', 'NL', true,
   '{"adapter": "recruitee", "company": "febo", "employer": "FEBO", "countries": ["NL"], "max_jobs": 200, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Recruitee Careers API)', 'https://docs.recruitee.com/reference/offers', 'Oferta pracodawcy: FEBO', true, now()),
  ('recruitee_geodis', 'GEODIS (NL, BE) – Recruitee', 'api', 'NL', true,
   '{"adapter": "recruitee", "company": "geodis", "employer": "GEODIS", "countries": ["NL","BE","DE"], "max_jobs": 100, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Recruitee Careers API)', 'https://docs.recruitee.com/reference/offers', 'Oferta pracodawcy: GEODIS', true, now())
on conflict (slug) do nothing;

-- Ustawowe płace minimalne obowiązujące w KAŻDEJ branży (pokazywane tylko przy ofertach bez stawki, z dopiskiem).
-- Holandia: wettelijk minimumloon od 1.07.2026, 21+ lat: 14,99 EUR/h brutto
--   https://www.rijksoverheid.nl/onderwerpen/minimumloon/bedragen-minimumloon/bedragen-minimumloon-2026 (odczyt 2026-12-10)
-- Niemcy: allgemeiner gesetzlicher Mindestlohn od 1.01.2026: 13,90 EUR/h brutto
--   https://www.bmas.de/DE/Arbeit/Arbeitsrecht/Mindestlohn/mindestlohn.html (odczyt 2026-12-10)
insert into public.sector_min_wages (country, category, amount, currency, period, applies_to, valid_from, source_url)
select c.country, cat, c.amount, 'EUR', 'hour', c.applies_to, c.valid_from, c.source_url
from (values
  ('NL', 14.99, 'ustawowa płaca minimalna w Holandii (od 21 lat) – obowiązuje w każdej branży', date '2026-07-01',
   'https://www.rijksoverheid.nl/onderwerpen/minimumloon/bedragen-minimumloon/bedragen-minimumloon-2026'),
  ('DE', 13.90, 'ustawowa płaca minimalna w Niemczech (Mindestlohn) – obowiązuje w każdej branży', date '2026-01-01',
   'https://www.bmas.de/DE/Arbeit/Arbeitsrecht/Mindestlohn/mindestlohn.html')
) as c(country, amount, applies_to, valid_from, source_url)
cross join unnest(array['warehouse','production','harvest','fish','hospitality','cleaning','construction','transport','care','other']) as cat
on conflict (country, category) do nothing;
