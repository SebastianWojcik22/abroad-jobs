-- Szwajcaria: nowe źródła ofert pracodawców z danymi JobPosting (schema.org), sprawdzone 2026-12-14.
-- Wszystkie: robots.txt pozwala na mapy i strony ofert; pobieramy uczciwym User-Agentem z odstępem 1 s.
--  * Lidl Schweiz (team.lidl.ch): mapa sitemap-jobs.xml, ok. 250 ofert (głównie sprzedawca/sprzedawczyni), JSON-LD z adresem.
--  * refline (apply.refline.ch): szwajcarski system rekrutacyjny ok. 120 pracodawców; mapy podane w robots.txt,
--    ok. 1550 ofert. Ta sama oferta ma kilka adresów (wersje językowe) – job_key zostawia jeden. Przeważają
--    specjaliści (urzędy, szpitale, inżynierowie), więc only_basic: bierzemy tylko proste prace.
--  * The Living Circle (hotele: Widder, Storchen, Castello del Sole, Alex Lake…): strona kariery softgarden, JSON-LD.
--  * Tenz (restauracje, Zurych): oficjalny publiczny feed Personio XML.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution, robots_ok, robots_checked_at)
values
  ('jsonld_lidl_ch', 'Lidl Schweiz (CH) – strona kariery', 'html', 'CH', true,
   '{"adapter": "jsonld_sitemap", "company": "lidl-schweiz", "employer": "Lidl Schweiz",
     "sitemap": "https://team.lidl.ch/de/sitemap-jobs.xml", "url_include": "/jobs/", "country": "CH", "countries": ["CH"],
     "max_jobs": 400, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (schema.org JobPosting)', 'https://team.lidl.ch/', 'Oferta pracodawcy: Lidl Schweiz', true, now()),
  ('jsonld_refline_ch', 'refline – strony kariery firm (CH)', 'html', 'CH', true,
   '{"adapter": "jsonld_sitemap", "company": "refline", "sitemaps_from_robots": "https://apply.refline.ch/robots.txt",
     "job_key": "refline\\.ch/(\\d+/\\d+)/", "prefer": ["/pub/de/", "/pub/1/"], "only_basic": true,
     "country": "CH", "countries": ["CH"], "max_jobs": 2500, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawców (schema.org JobPosting)', 'https://www.refline.io/agb.html', 'Oferta pracodawcy (system refline)', true, now()),
  ('jsonld_thelivingcircle', 'The Living Circle (CH, hotele) – strona kariery', 'html', 'CH', true,
   '{"adapter": "jsonld_sitemap", "company": "the-living-circle", "employer": "The Living Circle",
     "sitemap": "https://jobs.thelivingcircle.ch/sitemap.xml", "url_include": "/jobs/\\d+/", "country": "CH",
     "countries": ["CH"], "max_jobs": 100, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (schema.org JobPosting)', 'https://jobs.thelivingcircle.ch/', 'Oferta pracodawcy: The Living Circle', true, now()),
  ('personio_tenz', 'Tenz (CH, restauracje) – Personio', 'api', 'CH', true,
   '{"adapter": "personio", "company": "tenz", "employer": "Tenz", "country": "CH", "countries": ["CH"],
     "max_jobs": 100, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy (Personio XML)', 'https://developer.personio.de/docs/retrieving-open-job-positions', 'Oferta pracodawcy: Tenz', true, now())
on conflict (slug) do nothing;
