-- Minima regionalne (Szwajcaria: ustawowe płace minimalne kantonów).
-- sector_min_wages.region: '' = cały kraj, inaczej kod regionu (CH: kod kantonu, np. GE). Wybór dla oferty:
-- najpierw wiersz z regionem oferty (jobs.region), potem ogólnokrajowy.
alter table public.sector_min_wages add column region text not null default '';
alter table public.sector_min_wages drop constraint sector_min_wages_country_category_key;
alter table public.sector_min_wages add constraint sector_min_wages_country_category_region_key
  unique (country, category, region);

-- Kantonalne minima 2026 (brutto/h, bez dodatku urlopowego). Tylko branże bez ogólnokrajowej umowy zbiorowej
-- w tabeli (budowa, sprzątanie, hotele mają LMV / GAV Reinigung / L-GAV – ustawy kantonów ich nie zastępują).
-- Odczyt ze stron kantonów 2026-12-13:
--   GE 24,59 – https://www.ge.ch/appliquer-salaire-minimum-genevois/montant-calcul-du-salaire-minimum
--          rolnictwo 18,07 – https://www.ge.ch/actualite/salaire-minimum-genevois-2026-etablira-2459-fr-heure-1-10-2025
--   BS 22,20 – https://www.bs.ch/wsu/awa/arbeitsbeziehungen/loehne/mindestlohn
--   NE 21,35, rolnictwo 18,15 – https://www.ne.ch/sites/default/files/2026-02/SEMP_Memento_salaireminimum_2026_1.pdf
--   JU 21,40 – https://www.jura.ch/fr/Autorites/Administration/DES/Economie-et-Emploi-SEE/Conditions-de-travail/Conditions-de-travail/Salaires-minimaux.html
--   TI 20,00 (najniższa stawka z dekretu branżowego; ustawa: 20,00–20,50)
--          – https://m3.ti.ch/CAN/RLeggi/public/index.php/raccolta-leggi/pdfatto/atto/11921
insert into public.sector_min_wages (country, category, region, amount, currency, period, applies_to, valid_from, source_url)
select 'CH', cat, c.region, c.amount, 'CHF', 'hour', c.applies_to, c.valid_from, c.source_url
from (values
  ('GE', 24.59, 'ustawowa płaca minimalna kantonu Genewa – obowiązuje w każdej branży bez umowy zbiorowej', date '2026-01-01',
   'https://www.ge.ch/appliquer-salaire-minimum-genevois/montant-calcul-du-salaire-minimum'),
  ('BS', 22.20, 'ustawowa płaca minimalna kantonu Bazylea-Miasto – obowiązuje w każdej branży bez umowy zbiorowej', date '2026-01-01',
   'https://www.bs.ch/wsu/awa/arbeitsbeziehungen/loehne/mindestlohn'),
  ('NE', 21.35, 'ustawowa płaca minimalna kantonu Neuchâtel – obowiązuje w każdej branży bez umowy zbiorowej', date '2026-01-01',
   'https://www.ne.ch/sites/default/files/2026-02/SEMP_Memento_salaireminimum_2026_1.pdf'),
  ('JU', 21.40, 'ustawowa płaca minimalna kantonu Jura – obowiązuje w każdej branży bez umowy zbiorowej', date '2024-07-01',
   'https://www.jura.ch/fr/Autorites/Administration/DES/Economie-et-Emploi-SEE/Conditions-de-travail/Conditions-de-travail/Salaires-minimaux.html'),
  ('TI', 20.00, 'ustawowa płaca minimalna kantonu Ticino – najniższa stawka branżowa (20,00–20,50)', date '2026-01-01',
   'https://m3.ti.ch/CAN/RLeggi/public/index.php/raccolta-leggi/pdfatto/atto/11921')
) as c(region, amount, applies_to, valid_from, source_url)
cross join unnest(array['warehouse','production','fish','transport','care','other']) as cat
on conflict (country, category, region) do nothing;

insert into public.sector_min_wages (country, category, region, amount, currency, period, applies_to, valid_from, source_url) values
  ('CH', 'harvest', 'GE', 18.07, 'CHF', 'hour', 'płaca minimalna kantonu Genewa w rolnictwie i kwiaciarstwie', '2026-01-01',
   'https://www.ge.ch/actualite/salaire-minimum-genevois-2026-etablira-2459-fr-heure-1-10-2025'),
  ('CH', 'harvest', 'NE', 18.15, 'CHF', 'hour', 'płaca minimalna kantonu Neuchâtel w rolnictwie, winiarstwie i ogrodnictwie', '2026-01-01',
   'https://www.ne.ch/sites/default/files/2026-02/SEMP_Memento_salaireminimum_2026_1.pdf')
on conflict (country, category, region) do nothing;

-- Zajawki: minimum z regionem oferty ma pierwszeństwo przed ogólnokrajowym.
create or replace function public.public_teasers(max_rows int default 60)
returns table (
  id uuid, title text, country text, city text, salary_min numeric, salary_max numeric,
  salary_currency text, salary_period text, salary_type text, accommodation text,
  accommodation_cost numeric, accommodation_currency text, accommodation_cost_period text,
  published_at timestamptz, pay_score numeric, experience_level text, category text,
  min_wage_amount numeric, min_wage_currency text, min_wage_period text
)
language sql stable security definer set search_path = ''
as $$
  select j.id,
         coalesce(case when j.title_tr ->> 'src' = j.title then j.title_tr ->> 'pl' end, j.title),
         j.country, j.city, j.salary_min, j.salary_max, j.salary_currency, j.salary_period,
         j.salary_type, j.accommodation, j.accommodation_cost, j.accommodation_currency,
         j.accommodation_cost_period, j.published_at, j.pay_score, j.experience_level, j.category,
         case when j.salary_min is null then w.amount end,
         case when j.salary_min is null then w.currency end,
         case when j.salary_min is null then w.period end
  from public.jobs j
  left join lateral (
    select m.amount, m.currency, m.period from public.sector_min_wages m
    where m.country = j.country and m.category = j.category and m.is_active
      and m.region in ('', coalesce(j.region, ''))
    order by m.region desc
    limit 1
  ) w on true
  where j.review_status = 'approved' and j.segment = 'basic'
  order by case j.experience_level when 'none' then 0 when 'some' then 1 else 2 end,
           j.monthly_pln desc nulls last, j.pay_score desc nulls last, j.published_at desc nulls last
  limit least(greatest(max_rows, 1), 200)
$$;
