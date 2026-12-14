-- InJobs (injobs.com.pl): polska agencja zatrudnienia, KRAZ 16886 (wg stopki strony, sprawdzone 2026-12-15).
-- Oferty po polsku ze stawką i zakwaterowaniem: DE (większość), AT, NL, CH. Publiczne REST API WordPressa,
-- robots.txt bez zakazów dla /wp-json/ i stron ofert. Tylko kategoria „oferty-pracy-za-granica” (id 9),
-- tylko wpisy zmienione w ostatnich 60 dniach (starsze wpisy to archiwum lat poprzednich).
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution) values
(
  'injobs_pl', 'InJobs (DE, AT, NL, CH)', 'api', null, true,
  '{"adapter": "wp_rest", "base_url": "https://injobs.com.pl", "post_type": "posts", "query": {"categories": 9},
    "country": "auto", "per_page": 50, "max_pages": 6, "max_age_days": 60, "delay_s": 1,
    "content_end": ["*Szukasz innych ofert", "Szukasz innych ofert"]}'::jsonb,
  'Publiczne ogłoszenia agencji – potwierdzić zgodę przy rozmowie partnerskiej', 'https://injobs.com.pl/', 'Oferta agencji InJobs'
)
on conflict (slug) do nothing;

insert into public.agencies (name, website_url, offers_url, target_countries, contact_preference, outreach_notes)
select 'InJobs', 'https://injobs.com.pl', 'https://injobs.com.pl/oferty-pracy-za-granica/', array['DE','AT','NL','CH'], 'phone',
  'Pobieramy ich oferty automatycznie (injobs_pl, ~160 aktualnych, stawki w ~95%). KRAZ 16886 wg strony – sprawdzić w rejestrze. Zapytać o zgodę i współpracę.'
where not exists (select 1 from public.agencies a where lower(a.name) = 'injobs');
