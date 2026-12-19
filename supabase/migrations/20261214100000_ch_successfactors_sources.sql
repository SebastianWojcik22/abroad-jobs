-- Szwajcaria: strony kariery SAP SuccessFactors (adapter successfactors), sprawdzone 2026-12-14.
-- robots.txt zakazuje tylko /services/ (RSS), /talentcommunity/, /applybutton/ itp.; mapa ofert i strony ofert dozwolone.
--  * SV Group: stołówki firmowe, restauracje, catering (kucharz, pomoc kuchenna, zmywak, obsługa). Mapa zawiera też
--    oferty z Niemiec – zostają tylko szwajcarskie (4-cyfrowy kod pocztowy w adresie).
--  * Tertianum: domy seniora (pomoc pielęgniarska SRK, gospodarstwo domowe, kuchnia). Tylko CH; only_basic.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution, robots_ok, robots_checked_at)
values
  ('sf_svgroup', 'SV Group (CH, gastronomia) – strona kariery', 'html', 'CH', true,
   '{"adapter": "successfactors", "company": "sv-group", "employer": "SV Group",
     "sitemap": "https://jobs.sv-group.com/sitemap.xml", "url_include": "/job/", "country": "CH", "countries": ["CH"],
     "body_start": ["Stellenbeschreibung", "Description de poste"],
     "body_end": ["Das bieten wir dir", "Voici ce que nous te proposons", "Ich freue mich auf deine Bewerbung"],
     "max_jobs": 400, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy', 'https://jobs.sv-group.com/', 'Oferta pracodawcy: SV Group', true, now()),
  ('sf_tertianum', 'Tertianum (CH, domy seniora) – strona kariery', 'html', 'CH', true,
   '{"adapter": "successfactors", "company": "tertianum", "employer": "Tertianum",
     "sitemap": "https://jobs.tertianum.ch/sitemap.xml", "url_include": "/job/", "country": "CH", "countries": ["CH"],
     "assume_country": true, "only_basic": true,
     "body_start": ["Stellenbeschreibung", "Description de poste"],
     "body_end": ["Warum Tertianum?", "Pourquoi Tertianum", "Sind Sie interessiert?"],
     "max_jobs": 400, "delay_s": 1}'::jsonb,
   'Publiczne ogłoszenia pracodawcy', 'https://jobs.tertianum.ch/', 'Oferta pracodawcy: Tertianum', true, now())
on conflict (slug) do nothing;
