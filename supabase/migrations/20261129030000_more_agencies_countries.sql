-- Nowe kraje docelowe (oferty agencji) + nowe źródła z konkretnymi stawkami.
insert into public.country_settings (country, name_pl, flag, currency, hours_per_week, hours_assumption_note) values
  ('BE', 'Belgia', '🇧🇪', 'EUR', 38, 'Założenie: 38 h/tydz. (standard w Belgii)'),
  ('FR', 'Francja', '🇫🇷', 'EUR', 35, 'Założenie: 35 h/tydz. (ustawowy wymiar)'),
  ('LU', 'Luksemburg', '🇱🇺', 'EUR', 40, 'Założenie: 40 h/tydz.'),
  ('IE', 'Irlandia', '🇮🇪', 'EUR', 39, 'Założenie: 39 h/tydz.'),
  ('FO', 'Wyspy Owcze', '🇫🇴', 'DKK', 40, 'Założenie: 40 h/tydz.; korona farerska = DKK 1:1')
on conflict (country) do nothing;

insert into public.brand_pay_thresholds (brand_id, country, monthly_pln_min, monthly_pln_target)
select b.id, t.country, t.min, t.target from public.brands b,
  (values ('BE', 7000, 12000), ('FR', 6000, 10000), ('LU', 8000, 14000), ('IE', 7000, 12000), ('FO', 8000, 14000))
  as t(country, min, target)
where b.slug = 'pl'
on conflict (brand_id, country) do nothing;

-- Silverhand: międzynarodowa agencja (DE, NL, AT, NO, BE, IS, DK, CH), ustrukturyzowane pola ACF.
-- Publiczne REST API WordPressa, robots.txt bez zakazów (sprawdzone 2026-11-29). Dane rekruterów NIE są pobierane.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution) values
(
  'silverhand_eu', 'Silverhand (DE, NL, AT, NO, BE, IS)', 'api', null, true,
  '{"adapter": "wp_rest", "base_url": "https://silverhand.eu", "post_type": "job", "query": {"lang": "pl"},
    "country": "auto", "per_page": 100, "max_pages": 8, "delay_s": 1,
    "acf_map": {"country": "job_country", "city": "city", "salary": "job_salary",
                "accommodation": "job_accomodation", "employer": "company", "active": "is_active"}}'::jsonb,
  'Publiczne ogłoszenia agencji – potwierdzić zgodę przy rozmowie partnerskiej', 'https://silverhand.eu/', 'Oferta agencji Silverhand'
),
(
  'eurokontakt_eu', 'Eurokontakt Serwis (DE, FR, BE)', 'api', null, true,
  '{"adapter": "wp_rest", "base_url": "https://eurokontaktserwis.pl", "post_type": "oferty_pracy",
    "country": "auto", "per_page": 50, "max_pages": 2, "delay_s": 1}'::jsonb,
  'Publiczne ogłoszenia agencji – potwierdzić zgodę przy rozmowie partnerskiej', 'https://eurokontaktserwis.pl/', 'Oferta agencji Eurokontakt Serwis'
)
on conflict (slug) do nothing;

-- Do CRM: nowe agencje z rozpoznania (dane firmowe).
insert into public.agencies (name, website_url, offers_url, target_countries, contact_preference, outreach_notes)
select v.name, v.www, v.offers, v.countries, 'phone', v.note
from (values
  ('Silverhand', 'https://silverhand.eu', 'https://silverhand.eu/oferty-pracy/', array['DE','NL','AT','NO','BE','IS'], 'Pobieramy ich oferty automatycznie (silverhand_eu, ~500 ofert, stawki w 97%). Zapytać o zgodę i współpracę.'),
  ('Eurokontakt Serwis EU', 'https://eurokontaktserwis.pl', null, array['DE','FR','BE'], 'Pobieramy ich oferty automatycznie (eurokontakt_eu). Licencja nr 23874 wg ich ogłoszeń – sprawdzić w KRAZ.'),
  ('E&A Agencja Zatrudnienia', 'https://e-a.pl', null, array['NL'], 'Oferty NL na portalach (14,99 €/h + vakantiegeld). Brak feedu – telefon.'),
  ('APN Agencja Pracy', 'https://apnpraca.pl', null, array['NL'], 'Oferty NL na portalach. Brak feedu – telefon.'),
  ('Eastgate Recruitment', 'https://eastgaterecruitment.com', null, array['NO','BE','AT','NL'], 'Ich API ma oferty z 2022 – zapytać, czy publikują aktualne.'),
  ('Eterni', 'https://eterni.no', null, array['NO'], 'Przetwórstwo ryb okolice Bergen; zakwaterowanie od 5000 NOK/mies.'),
  ('Werckpost Polska', 'https://werckpost.pl', null, array['NL'], 'Oferty NL na portalach. Brak feedu – telefon.')
) as v(name, www, offers, countries, note)
where not exists (select 1 from public.agencies a where lower(a.name) = lower(v.name));
