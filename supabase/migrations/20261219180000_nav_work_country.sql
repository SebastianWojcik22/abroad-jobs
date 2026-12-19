-- Kraj pracy ofert z NAV (19.12.2026): import wpisywał zawsze „NO”, a NAV ma też oferty z pracą za granicą
-- (Cypr, Hiszpania, Grecja, CERN w Szwajcarii). Poprawiamy kraj według workLocations.country z ogłoszenia.
-- Kraj spoza listy obsługiwanych (np. CY, ES) nie przejdzie kontroli (country_unsupported) i zejdzie ze strony.
-- Ta sama mapa co engine/app/countries.py (NAV_COUNTRY).
with m(nav, iso) as (
  values ('NORGE', 'NO'), ('SVERIGE', 'SE'), ('DANMARK', 'DK'), ('FINLAND', 'FI'), ('ISLAND', 'IS'),
         ('FÆRØYENE', 'FO'), ('SVEITS', 'CH'), ('TYSKLAND', 'DE'), ('ØSTERRIKE', 'AT'), ('NEDERLAND', 'NL'),
         ('BELGIA', 'BE'), ('LUXEMBOURG', 'LU'), ('FRANKRIKE', 'FR'), ('IRLAND', 'IE'), ('STORBRITANNIA', 'GB'),
         ('SPANIA', 'ES'), ('PORTUGAL', 'PT'), ('ITALIA', 'IT'), ('HELLAS', 'GR'), ('KYPROS', 'CY'),
         ('MALTA', 'MT'), ('POLEN', 'PL'), ('ESTLAND', 'EE'), ('LATVIA', 'LV'), ('LITAUEN', 'LT'),
         ('TSJEKKIA', 'CZ'), ('KROATIA', 'HR'), ('BULGARIA', 'BG'), ('ROMANIA', 'RO'), ('TYRKIA', 'TR')
), src as (
  select j.id, coalesce(m.iso, 'XX') as iso
  from public.jobs j
  join public.sources s on s.id = j.primary_source_id and s.slug = 'nav_no'
  join public.raw_jobs r on r.id = j.raw_job_id
  left join m on m.nav = upper(trim(r.payload -> 'workLocations' -> 0 ->> 'country'))
  where coalesce(trim(r.payload -> 'workLocations' -> 0 ->> 'country'), '') <> ''
)
update public.jobs j
set country = src.iso,
    -- zatwierdzona oferta z innym krajem schodzi od razu; nocna kontrola oceni ją od nowa
    review_status = case when j.review_status = 'approved' and not j.review_manual and src.iso <> 'NO'
                         then 'pending' else j.review_status end
from src
where src.id = j.id and j.country is distinct from src.iso;
