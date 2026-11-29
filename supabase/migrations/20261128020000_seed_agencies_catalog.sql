-- Startowa lista do dzwonienia: agencje z katalogu źródeł (sources/KATALOG_ZRODEL.md).
-- Tylko dane firmowe z ich stron; telefony uzupełniasz w panelu (CRM -> agencja -> Dane kontaktowe).
insert into public.agencies (name, website_url, offers_url, target_countries, contact_preference, outreach_notes)
select v.name, v.www, v.offers, v.countries, 'phone', v.note
from (values
  ('AB Job Service Polska', 'https://abpraca.pl', 'https://abpraca.pl/oferty-pracy/', array['NL'], 'Już pobieramy ich oferty automatycznie (źródło ab_job_service_nl) – zapytać o zgodę i współpracę.'),
  ('Covebo', 'https://www.covebo.pl', null, array['NL','DE'], 'Oferty przez WordPress REST, ale głównie praca w PL – zapytać o feed ofert zagranicznych.'),
  ('OTTO Work Force', 'https://www.otto-workforce.pl', null, array['NL','DE'], 'Najczęściej polecana agencja w NL.'),
  ('Euro Personnel', 'https://www.europersonnel.pl', 'https://www.europersonnel.pl/praca-sezonowa', array['NL'], 'Praca sezonowa NL.'),
  ('InJobs', 'https://injobs.com.pl', null, array['NL'], 'Farmy, pakowanie, logistyka; zakwaterowanie przez agencję.'),
  ('Jobzone', 'https://jobzone.pl', null, array['NO','SE'], 'Szczecin; fachowcy z praktyką (budowa).'),
  ('Nordic Career', null, null, array['FI'], 'Rekrutuje do turystyki w Laponii (m.in. Harriniva).'),
  ('adsjob', 'https://www.adsjob.com', null, array['CH','AT','DE'], 'Sezon hotelarski w Alpach.')
) as v(name, www, offers, countries, note)
where not exists (select 1 from public.agencies a where lower(a.name) = lower(v.name));
