-- Szwajcaria: kolejne strony kariery z danymi JobPosting (adapter jsonld_sitemap), sprawdzone 2026-12-14.
--  * McDonald's Schweiz (jobs.mcdonalds.ch): robots.txt bez zakazów, indeks map (osobna mapa na restauracje i język);
--    bierzemy mapy niemieckie (-de-ch.xml), ok. 180 ofert, głównie „Crew”.
--  * fenaco (LANDI, Volg, TopShop, Ernst Sutter, Landtechnik…): brak mapy ofert; publiczna lista ofert
--    systemu Prospective (ohws.prospective.ch, robots.txt: „Disallow:” puste) stronicowana po 7 ofert,
--    strony ofert na jobs.fenaco.com (robots.txt: „Allow: /”) z JSON-LD. Ok. 630 ofert, bierzemy tylko proste prace.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution, robots_ok, robots_checked_at)
values
  ('jsonld_mcdonalds_ch', 'McDonald''s Schweiz (CH) – strona kariery', 'html', 'CH', true,
   '{"adapter": "jsonld_sitemap", "company": "mcdonalds-ch", "employer": "McDonald''s Schweiz",
     "sitemap": "https://jobs.mcdonalds.ch/sitemap.xml", "sitemap_include": "-de-ch\\.xml$", "url_include": "/job/",
     "country": "CH", "countries": ["CH"], "max_jobs": 400, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (schema.org JobPosting)', 'https://jobs.mcdonalds.ch/', 'Oferta pracodawcy: McDonald''s Schweiz', true, now()),
  ('jsonld_fenaco', 'fenaco (LANDI, Volg, TopShop) – strona kariery', 'html', 'CH', true,
   '{"adapter": "jsonld_sitemap", "company": "fenaco",
     "listing": {"url": "https://ohws.prospective.ch/public/v1/careercenter/1001859/?lang=de&offset={offset}",
                 "link": "class=\"job job-\\d+\"[^>]*href=\"([^\"]+)\"", "step": 7, "max_pages": 250},
     "url_include": "jobs\\.fenaco\\.com/", "only_basic": true, "country": "CH", "countries": ["CH"],
     "body_start": ["Diese Aufgaben begeistern", "Auf diese Aufgaben freuen", "Des tâches passionnantes"],
     "body_end": ["Ihre Ansprechperson", "Deine Ansprechperson", "Votre interlocuteur", "Darauf können Sie sich freuen",
                  "Bewerbungsinformation", "Ihr Recruiter", "Entdecken Sie Ihre Vorteile", "Entdecke deine Vorteile",
                  "Avantages à découvrir"],
     "max_jobs": 1000, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (schema.org JobPosting)', 'https://jobs.fenaco.com/', 'Oferta pracodawcy: grupa fenaco-LANDI', true, now())
on conflict (slug) do nothing;
