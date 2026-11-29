-- Polish Workers: agencja rekrutująca do 12 krajów (IE, NO, SE, DE, NL, CH, AT, DK, FI, FR, IS, BE), stawki w tytułach.
-- Oferty jako wpisy WordPressa (REST API), robots.txt blokuje tylko /wp-admin/; bierzemy wpisy z ostatnich 120 dni.
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution) values (
  'polishworkers_eu', 'Polish Workers (IE, NO, SE, CH, DE, NL, AT, DK…)', 'api', null, true,
  '{"adapter": "wp_rest", "base_url": "https://polishworkers.pl", "post_type": "posts", "country": "auto",
    "max_age_days": 120, "per_page": 100, "max_pages": 3, "delay_s": 1}'::jsonb,
  'Publiczne ogłoszenia agencji – potwierdzić zgodę przy rozmowie partnerskiej', 'https://polishworkers.pl/', 'Oferta agencji Polish Workers'
) on conflict (slug) do nothing;

insert into public.agencies (name, website_url, offers_url, target_countries, contact_preference, outreach_notes)
select 'Polish Workers', 'https://polishworkers.pl', 'https://polishworkers.pl/jobs/', array['IE','NO','SE','CH','DE','NL','AT','DK'], 'phone',
       'Pobieramy ich oferty automatycznie (polishworkers_eu, ~100 świeżych ofert, stawki w ~90%).'
where not exists (select 1 from public.agencies where lower(name) = 'polish workers');
