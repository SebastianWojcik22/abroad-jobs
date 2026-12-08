-- Link2Work (KRAZ nr 4570 wg ich strony kontakt/polityka prywatności): oferty NL/DE/BE ze stawkami (często netto/tydz.).
-- Publiczne REST API WordPressa (typ "oferty-pracy"), robots.txt bez zakazów (sprawdzone 2026-12-08).
-- Stare ogłoszenia zostają opublikowane -> bierzemy tylko zmodyfikowane w ostatnich 45 dniach; oferty po ukraińsku pomijamy.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution) values
(
  'link2work_eu', 'Link2Work (NL, DE, BE)', 'api', null, true,
  '{"adapter": "wp_rest", "base_url": "https://link2work.pl", "post_type": "oferty-pracy",
    "country": "auto", "per_page": 100, "max_pages": 4, "delay_s": 1, "max_age_days": 45,
    "exclude_title": "[А-Яа-яІіЇїЄєҐґ]"}'::jsonb,
  'Publiczne ogłoszenia agencji – potwierdzić zgodę przy rozmowie partnerskiej', 'https://link2work.pl/', 'Oferta agencji Link2Work'
)
on conflict (slug) do nothing;

insert into public.agencies (name, website_url, offers_url, kraz_id, target_countries, contact_preference, outreach_notes)
select 'Link2Work', 'https://link2work.pl', 'https://link2work.pl/oferty-pracy/', '4570', array['NL','DE','BE'], 'phone',
       'KRAZ 4570 wg ich strony. Pobieramy ich oferty automatycznie (link2work_eu, ~190 aktualnych, stawki w ~99%). Zapytać o zgodę i współpracę.'
where not exists (select 1 from public.agencies a where lower(a.name) = 'link2work');
