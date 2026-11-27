-- Pierwsza agencja z prostą pracą: AB Job Service Polska (Holandia: produkcja, magazyn, ogrodnictwo).
-- Oferty przez publiczne REST API WordPressa + strona oferty (robots.txt: brak zakazów, sprawdzone 2026-11-27).
insert into public.sources (slug, name, type, country, config, license, license_url, attribution) values (
  'ab_job_service_nl',
  'AB Job Service (Holandia)',
  'api',
  'NL',
  '{
     "adapter": "wp_rest",
     "base_url": "https://abpraca.pl",
     "post_type": "oferta-pracy",
     "country": "NL",
     "employer_name": "Klient AB Job Service (nazwa nieujawniona)",
     "per_page": 50,
     "max_pages": 3,
     "detail": true,
     "delay_s": 2,
     "labels": {"city": "Lokalizacja", "start_date": "Start pracy", "salary": "Stawka", "pairs": "Dla par"}
   }'::jsonb,
  'Publiczne ogłoszenia agencji – brak licencji; potwierdzić zgodę przy rozmowie partnerskiej',
  'https://abpraca.pl/',
  'Oferta agencji AB Job Service Polska'
) on conflict (slug) do nothing;
