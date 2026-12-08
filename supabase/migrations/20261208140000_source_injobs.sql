-- InJobs (KRAZ nr 16886 wg ich strony): oferty DE/AT ze stawkami brutto/h, zakwaterowaniem i dietami.
-- Publiczne REST API WordPressa (posty z kategorii 9 "Oferty pracy"), robots.txt bez zakazów (sprawdzone 2026-12-08).
-- Starsze wpisy (>60 dni) pomijamy -> zdjęte z listy wygasają (full_listing).
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution) values
(
  'injobs_eu', 'InJobs (DE, AT)', 'api', null, true,
  '{"adapter": "wp_rest", "base_url": "https://injobs.com.pl", "post_type": "posts", "query": {"categories": 9},
    "country": "auto", "per_page": 100, "max_pages": 3, "delay_s": 1, "max_age_days": 60,
    "content_end": ["❓ FAQ", "📚 Powiązane"]}'::jsonb,
  'Publiczne ogłoszenia agencji – potwierdzić zgodę przy rozmowie partnerskiej', 'https://injobs.com.pl/', 'Oferta agencji InJobs'
)
on conflict (slug) do nothing;

update public.agencies
set kraz_id = '16886',
    target_countries = array['DE','AT','NL','CH','DK'],
    offers_url = 'https://injobs.com.pl/oferty-pracy-za-granica/',
    outreach_notes = 'KRAZ 16886 wg ich strony. Pobieramy ich oferty automatycznie (injobs_eu, ~170 aktualnych, stawki w ~90%). Zapytać o zgodę i współpracę.'
where lower(name) = 'injobs';
