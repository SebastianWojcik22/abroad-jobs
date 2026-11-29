-- Nowe wiarygodne źródła ofert + agencje z numerami KRAZ (podawanymi przez same agencje; potwierdzić w rejestrze).
insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url, attribution) values
(
  'carriere_nl', 'Carrière International (NL) – KRAZ 691', 'api', 'NL', true,
  '{"adapter": "wp_rest", "base_url": "https://carriere.international", "post_type": "job-offers",
    "country": "auto", "default_country": "NL", "per_page": 100, "max_pages": 2, "detail": true, "delay_s": 1,
    "labels": {"city": "Lokalizacja"}, "content_end": ["Wypełniasz FORMULARZ", "Gwarancja wynagrodzenia"],
    "employer_title_regex": "(?:–|M/K\\)?\\s?-)\\s*([^–]+?)\\s*$"}'::jsonb,
  'Publiczne ogłoszenia agencji – potwierdzić zgodę przy rozmowie partnerskiej', 'https://carriere.international/', 'Oferta agencji Carrière International'
),
(
  'gastamo_de', 'Gastamo Job Service (DE, AT, CH)', 'api', null, true,
  '{"adapter": "wp_rest", "base_url": "https://gastamo.pl", "post_type": "oferty_pracy", "country": "auto",
    "max_age_days": 45, "per_page": 100, "max_pages": 2, "detail": true, "delay_s": 1,
    "labels": {"salary": "Wynagrodzenie", "city": "Miejsce pracy"}, "content_end": ["Administratorem Twoich danych"],
    "employer_regex": "(?:[Ff]irma|[Pp]racodawca)\\s+([A-ZÄÖÜ][\\w&.\\- ]{1,60}?(?:GmbH & Co\\. KG|GmbH|AG|KG|mbH|e\\.K\\.|OG|SE|AS|AB|B\\.V\\.|BV|Ltd))\\b"}'::jsonb,
  'Publiczne ogłoszenia agencji – potwierdzić zgodę przy rozmowie partnerskiej', 'https://gastamo.pl/', 'Oferta agencji Gastamo Job Service'
)
on conflict (slug) do nothing;

update public.agencies set kraz_id = '385', outreach_notes = coalesce(outreach_notes, '') || ' KRAZ nr 385 (wg ich materiałów).'
where lower(name) = 'e&a agencja zatrudnienia' and kraz_id is null;

insert into public.agencies (name, kraz_id, website_url, target_countries, contact_preference, outreach_notes)
select v.name, v.kraz, v.www, v.countries, 'phone', v.note
from (values
  ('Carrière International', '691', 'https://carriere.international', array['NL','DK'], 'Certyfikat nr 691 (Marszałek Woj. Opolskiego). Pobieramy ich oferty automatycznie (carriere_nl): magazyny Arvato, DSV, Jumbo, Albert Heijn.'),
  ('Flexcraft', '273', 'https://flexcraft.nl/pl/polska/', array['NL'], 'KRAZ 273 wg ich strony. Brak feedu – telefon.'),
  ('Up Recruitment', '13887', 'https://up-recruitment.pl', array['NL'], 'KRAZ 13887 wg ich materiałów; magazyny, supermarkety, sortownie. Brak feedu – telefon.'),
  ('HOBIJ', '7749', null, array['NL'], 'KRAZ 7749 wg ich profilu. Brak feedu – telefon.'),
  ('PersonalSOS Sp. z o.o.', '31892', 'https://personalsos.pl', array['DE','NO','AT'], 'KRAZ 31892 wg ich ogłoszeń (Kraków).'),
  ('Praca International', '35389', 'https://www.pracainternational.pl', array['NL','DE'], 'KRAZ 35389 wg ich strony (Kraków).'),
  ('PrismaWorx', '23700', 'https://prismaworx.pl', array['NL','BE'], 'KRAZ 23700 wg ich profilu (Opole).'),
  ('Gastamo Job Service (KAPIGO Kmiecik i wspólnicy Sp.K.)', null, 'https://gastamo.pl', array['DE','AT','CH','NO','IE'], 'KRS 0000922106, Tarnów. Pobieramy ich oferty automatycznie (gastamo_de), z nazwami pracodawców. KRAZ do potwierdzenia.')
) as v(name, kraz, www, countries, note)
where not exists (select 1 from public.agencies a where lower(a.name) = lower(v.name) or (v.kraz is not null and a.kraz_id = v.kraz));
