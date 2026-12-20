-- Pierwsze źródło spoza Europy (20.12.2026, zakres = cały świat): Mr Apple, sadownik i pakownia w Hawke's Bay
-- (Nowa Zelandia), oferty sezonowe (pakownia, sprzątanie, wózek widłowy, kierowcy). Publiczne API Greenhouse
-- Job Board – oferty publikuje sam pracodawca. Lokalizacja w ogłoszeniach to „ALL”, więc kraj NZ z konfiguracji.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, robots_ok, robots_checked_at, fetch_interval_hours)
values
  ('greenhouse_mrapple', 'Mr Apple (Greenhouse)', 'api', 'NZ', true,
   '{"adapter":"greenhouse","company":"mrapple","employer":"Mr Apple","country":"NZ","countries":["NZ"],"max_jobs":100,"delay_s":1,"only_basic":true}'::jsonb,
   'Publiczne API Greenhouse Job Board (oferty publikowane przez pracodawcę)', 'https://developers.greenhouse.io/job-board.html', true, now(), 24)
on conflict (slug) do nothing;

-- Aramark ma też oferty w Luksemburgu (stołówki w Kirchbergu).
update public.sources
set config = jsonb_set(config, '{countries}', '["BE","NL","DE","LU"]'::jsonb)
where slug = 'recruitee_aramark' and not (config->'countries') ? 'LU';
