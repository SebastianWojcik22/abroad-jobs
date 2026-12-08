-- Katalog pracodawców z OpenStreetMap (hotele, schroniska, kempingi, restauracje) – tylko dane firmowe.
-- Licencja ODbL: wymagane oznaczenie "© OpenStreetMap contributors"; przy publicznym udostępnianiu bazy pochodnej – share-alike.
-- Nie jest to źródło ofert (wyłączone z pobierania ofert), tylko źródło kontaktów do CRM.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution)
values ('osm_employers', 'OpenStreetMap – katalog pracodawców (turystyka)', 'api', null, false,
        '{"adapter": "osm", "note": "uruchamiane: python -m app osm --country CH"}'::jsonb,
        'ODbL 1.0', 'https://www.openstreetmap.org/copyright', '© OpenStreetMap contributors')
on conflict (slug) do nothing;
