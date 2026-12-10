-- Pracodawcy publikujący oferty przez publiczne API systemów rekrutacyjnych (adapter app/sources/ats.py).
-- Recruitee Careers API / Greenhouse Job Board API / Personio XML – oficjalne interfejsy do publikacji ofert,
-- bez klucza, robots.txt bez zakazów (sprawdzone 2026-12-10). Tylko proste stanowiska (filtr tytułu w adapterze).
-- SmartRecruiters pominięty: robots.txt api.smartrecruiters.com zabrania wszystkim poza LinkedInBot.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution, robots_ok, robots_checked_at)
values
  ('recruitee_leonardohotels', 'Leonardo Hotels (NL) – Recruitee', 'api', 'NL', true,
   '{"adapter": "recruitee", "company": "leonardohotels", "employer": "Leonardo Hotels", "countries": ["NL","DE","AT","BE","CH"], "max_jobs": 300, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Recruitee Careers API)', 'https://docs.recruitee.com/reference/offers', 'Oferta pracodawcy: Leonardo Hotels', true, now()),
  ('recruitee_newrest', 'Newrest (AT) – Recruitee', 'api', 'AT', true,
   '{"adapter": "recruitee", "company": "newrest", "employer": "Newrest", "countries": ["AT","DE","CH","NL","BE"], "max_jobs": 100, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Recruitee Careers API)', 'https://docs.recruitee.com/reference/offers', 'Oferta pracodawcy: Newrest', true, now()),
  ('recruitee_aviapartner', 'Aviapartner (NL, BE) – Recruitee', 'api', null, true,
   '{"adapter": "recruitee", "company": "aviapartner", "employer": "Aviapartner", "countries": ["NL","BE","DE"], "max_jobs": 100, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Recruitee Careers API)', 'https://docs.recruitee.com/reference/offers', 'Oferta pracodawcy: Aviapartner', true, now()),
  ('recruitee_dnata', 'dnata (NL) – Recruitee', 'api', 'NL', true,
   '{"adapter": "recruitee", "company": "dnata", "employer": "dnata", "countries": ["NL","CH","DE"], "max_jobs": 100, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Recruitee Careers API)', 'https://docs.recruitee.com/reference/offers', 'Oferta pracodawcy: dnata', true, now()),
  ('recruitee_dpd', 'DPD (NL) – Recruitee', 'api', 'NL', true,
   '{"adapter": "recruitee", "company": "dpd", "employer": "DPD", "countries": ["NL","BE","DE"], "max_jobs": 100, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Recruitee Careers API)', 'https://docs.recruitee.com/reference/offers', 'Oferta pracodawcy: DPD', true, now()),
  ('recruitee_aramark', 'Aramark (BE) – Recruitee', 'api', 'BE', true,
   '{"adapter": "recruitee", "company": "aramark", "employer": "Aramark", "countries": ["BE","NL","DE"], "max_jobs": 100, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Recruitee Careers API)', 'https://docs.recruitee.com/reference/offers', 'Oferta pracodawcy: Aramark', true, now()),
  ('greenhouse_rubyhotels', 'Ruby Hotels – Greenhouse', 'api', null, true,
   '{"adapter": "greenhouse", "company": "rubyhotels", "employer": "Ruby Hotels", "countries": ["CH","DE","AT","NL","SE","IE"], "max_jobs": 100, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Greenhouse Job Board API)', 'https://developers.greenhouse.io/job-board.html', 'Oferta pracodawcy: Ruby Hotels', true, now()),
  ('personio_vapiano', 'Vapiano (DE) – Personio', 'api', 'DE', true,
   '{"adapter": "personio", "company": "vapiano", "employer": "Vapiano", "country": "DE", "countries": ["DE","AT","NL","CH"], "max_jobs": 100, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Personio XML)', 'https://developer.personio.de/docs/retrieving-open-job-positions', 'Oferta pracodawcy: Vapiano', true, now())
on conflict (slug) do nothing;

-- Szwajcaria, hotele i gastronomia: L-GAV (ogólnie obowiązujący układ zbiorowy branży), art. 10, kategoria I a –
-- pracownik bez wykształcenia zawodowego (ohne Berufslehre), od 18 lat, pełny etat: 3'713 CHF/mies. w 2026 r.
-- Źródło: https://l-gav.ch/vertrag-aktuell/iii-lohn/art-10-mindestloehne (odczyt 2026-12-10).
-- Pokazywane tylko przy ofertach bez stawki, z dopiskiem, że to minimum branżowe, nie kwota z ogłoszenia.
insert into public.sector_min_wages (country, category, amount, currency, period, applies_to, valid_from, source_url) values
  ('CH', 'hospitality', 3713, 'CHF', 'month', 'hotele i gastronomia (L-GAV) – pracownik bez wykształcenia zawodowego, pełny etat',
   '2026-01-01', 'https://l-gav.ch/vertrag-aktuell/iii-lohn/art-10-mindestloehne')
on conflict (country, category) do nothing;
