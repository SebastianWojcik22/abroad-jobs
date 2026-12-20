-- Niemcy: Bundesagentur für Arbeit, Jobsuche-API (oficjalne publiczne API urzędu, klucz publiczny z dokumentacji).
-- robots.txt www.arbeitsagentur.de: Allow: / (2026-12-20). Limit 300 ofert na przebieg (koszt tłumaczeń/opisów ok. 1 zł dziennie).
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution, robots_ok, robots_checked_at, fetch_interval_hours)
values
  ('bundesagentur_jobsuche', 'Bundesagentur für Arbeit (DE) – Jobsuche', 'api', 'DE', true,
   '{"adapter": "bundesagentur", "days_back": 3, "page_size": 100, "max_pages": 2, "max_details": 300, "only_basic": true, "delay_s": 0.5}'::jsonb,
   'Publiczne ogłoszenia Bundesagentur für Arbeit (Jobsuche API)', 'https://jobsuche.api.bund.dev', 'Oferta: Bundesagentur für Arbeit', true, now(), 24)
on conflict (slug) do nothing;
