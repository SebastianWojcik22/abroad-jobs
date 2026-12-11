-- Specjaliści także z urzędowych źródeł (NAV, JobTech, FOREM). Dotąd brały tylko proste prace.
-- Sekcję „Specjaliści” i branżę nadaje silnik po tytule; tu tylko rozszerzamy, co pobieramy.

-- NAV (Norwegia), kody STYRK-08: 25/35 IT, 214–216/311–312 inżynierowie i technicy, 24/33 biznes i sprzedaż,
-- 41–43 biuro, 12–14 kierownictwo, 22 zdrowie.
update sources
set config = config || jsonb_build_object(
  'pro_styrk_prefixes',
  jsonb_build_array('25', '35', '214', '215', '216', '311', '312', '24', '33', '41', '42', '43', '12', '13', '14', '22')
)
where slug = 'nav_no';

-- JobTech (Szwecja): dodatkowe zapytania o specjalistów.
update sources
set config = jsonb_set(
  config,
  '{queries}',
  coalesce(config -> 'queries', '[]'::jsonb) || jsonb_build_array(
    'systemutvecklare', 'mjukvaruutvecklare', 'it-tekniker', 'it-support', 'devops', 'dataingenjör',
    'nätverkstekniker', 'ingenjör', 'ekonomiassistent', 'redovisningsekonom', 'kundtjänst', 'projektledare',
    'butikschef', 'sjuksköterska'
  )
)
where slug = 'jobtech_se'
  and not coalesce(config -> 'queries', '[]'::jsonb) ? 'systemutvecklare';

-- FOREM (Belgia), kody ROME: M18 = informatyka i telekomunikacja (także przy wymaganych studiach).
update sources
set config = config || jsonb_build_object('pro_code_prefixes', jsonb_build_array('M18'))
where slug = 'forem_be';
