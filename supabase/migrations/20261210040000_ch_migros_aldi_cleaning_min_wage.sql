-- Szwajcaria: strony kariery pracodawców z mapą ofert (sitemap) i danymi JobPosting (schema.org) – adapter jsonld_sitemap.
-- robots.txt pozwala na strony ofert i podaje mapę ofert (sprawdzone 2026-12-10).
-- Migros: mapa zawiera tylko część ofert (ok. 90 aktualnych); /api i /search są zakazane w robots.txt, więc ich nie używamy.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution, robots_ok, robots_checked_at)
values
  ('jsonld_migros', 'Grupa Migros (CH) – strona kariery', 'html', 'CH', true,
   '{"adapter": "jsonld_sitemap", "company": "migros", "sitemap": "https://jobs.migros.ch/de/jobs-sitemap.xml",
     "url_include": "/de/unsere-unternehmen/job/", "country": "CH", "countries": ["CH"],
     "body_start": ["Was Sie bewegen"], "body_end": ["Was wir Ihnen bieten", "Bewerbung & Kontakt"],
     "max_jobs": 300, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (schema.org JobPosting)', 'https://jobs.migros.ch/de/impressum', 'Oferta pracodawcy: Grupa Migros', true, now()),
  ('jsonld_aldisuisse', 'ALDI SUISSE (CH) – strona kariery', 'html', 'CH', true,
   '{"adapter": "jsonld_sitemap", "company": "aldi-suisse", "employer": "ALDI SUISSE",
     "sitemap": "https://www.jobs.aldi.ch/sitemap.xml?sitemap=jobs&cHash=7bf40b2db24ce38b924669e5cc66b95d",
     "url_include": "/job/", "country": "CH", "countries": ["CH"], "max_jobs": 200, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (schema.org JobPosting)', 'https://www.jobs.aldi.ch/', 'Oferta pracodawcy: ALDI SUISSE', true, now())
on conflict (slug) do nothing;

-- Sprzątanie, Szwajcaria niemieckojęzyczna: GAV Reinigungsbranche Deutschschweiz 2026–2029 (allgemeinverbindlich),
-- Unterhaltsreinigung od 1.01.2026: 21,40 CHF/h (bez dodatku urlopowego 8,33%). Odczyt z ulotki Unia 2026-12-10.
insert into public.sector_min_wages (country, category, amount, currency, period, applies_to, valid_from, source_url) values
  ('CH', 'cleaning', 21.40, 'CHF', 'hour', 'sprzątanie (GAV Reinigung, Szwajcaria niemieckojęzyczna) – sprzątanie bieżące, bez dodatku urlopowego',
   '2026-01-01', 'https://unia.ch/fileadmin/user_upload/Beruf-Branchen/Reinigung/PB32813_Falzflyer_DE_GAV_Reinigung_def.pdf')
on conflict (country, category) do nothing;
