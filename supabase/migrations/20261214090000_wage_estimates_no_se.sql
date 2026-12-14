-- Szacunek stawki (D17) także dla Norwegii i Szwecji: tam jest najwięcej ofert bez stawki w ogłoszeniu.
-- Te same zasady co dla CH: tylko oficjalna statystyka płac, 25. centyl – mediana, miesięcznie brutto,
-- w przeliczeniu na pełny etat; grupy zawodów z krajowej wersji ISCO-08. Brak danych regionalnych → region ''.
--
-- Norwegia: SSB, tabela 11418 „Månedslønn … etter yrke”, rok 2025, wszystkie sektory, obie płcie, „I alt”
-- (pełny i niepełny etat, przeliczone na pełny etat), Median i Nedre kvartil. Grupy STYRK-08, 2 cyfry
-- (te same kody co CH-ISCO-19). Pominięte 00 (nieznany zawód) i 01–03 (wojsko). Odczyt API 2026-12-14.
-- Szwecja: SCB, tabela AM0110B/LoneSpridSektorYrkAN „Genomsnittlig månadslön och lönespridning … yrkesgrupp
-- (SSYK 2012)”, rok 2025, samtliga sektorer, totalt, Medianlön i 25:e percentilen. SCB nie publikuje
-- percentyli dla grup 2-cyfrowych, więc grupy SSYK 2012 są 3-cyfrowe. Pominięte grupy bez danych („..”)
-- i wojsko (011–031). Odczyt API 2026-12-14.

-- Źródło szacunku pokazywane na karcie oferty („wg …”), osobno dla każdego kraju.
alter table public.wage_estimates add column if not exists source_name text;
update public.wage_estimates set source_name = 'urzędu statystycznego Szwajcarii (BFS, 2024)'
where country = 'CH' and source_name is null;

insert into public.wage_estimates
  (country, region, occupation, occupation_label, p25, median, currency, period, year, source_url, source_name)
select 'NO', '', v.occupation, v.label, v.p25, v.median, 'NOK', 'month', 2025,
  'https://www.ssb.no/statbank/table/11418/', 'urzędu statystycznego Norwegii (SSB, 2025)'
from (values
  ('11', '11 Politikere og toppledere', 62500, 84370),
  ('12', '12 Administrative og merkantile ledere', 70830, 86720),
  ('13', '13 Ledere av enheter for vareproduksjon og tjenesteyting', 66740, 79130),
  ('14', '14 Ledere i hotell, restaurant, varehandel mv.', 46470, 55360),
  ('21', '21 Realister, sivilingeniører mv.', 64630, 77940),
  ('22', '22 Medisinske yrker', 54350, 60930),
  ('23', '23 Undervisningsyrker', 52910, 57860),
  ('24', '24 Rådgivere innen økonomi, administrasjon og salg', 55570, 65000),
  ('25', '25 IKT-rådgivere', 62500, 75410),
  ('26', '26 Juridiske, samfunnsvitenskapelige og humanistiske yrker', 54610, 62290),
  ('31', '31 Ingeniører mv.', 59230, 70380),
  ('32', '32 Helserelaterte yrker', 46540, 54170),
  ('33', '33 Medarbeidere innen økonomi, administrasjon og salg', 52080, 62080),
  ('34', '34 Yrker innen kultur, idrett mv.', 44980, 51540),
  ('35', '35 IKT-teknikere', 51450, 62260),
  ('41', '41 Kontormedarbeidere', 44480, 49530),
  ('42', '42 Kundeserviceyrker', 39150, 45000),
  ('43', '43 Økonomi- og logistikkmedarbeidere', 45260, 51700),
  ('44', '44 Postbud, arkiv- og personalkontormedarbeidere', 43580, 45340),
  ('51', '51 Yrker innen personlig tjenesteyting', 36860, 42640),
  ('52', '52 Salgsyrker', 34460, 42050),
  ('53', '53 Pleie- og omsorgsarbeidere', 39760, 44860),
  ('54', '54 Sikkerhetsarbeidere', 41750, 47450),
  ('61', '61 Jordbrukere', 32740, 40590),
  ('62', '62 Skogbrukere, fiskere mv.', 46780, 57410),
  ('71', '71 Byggearbeidere', 44050, 49040),
  ('72', '72 Metall- og maskinarbeidere', 44420, 50750),
  ('73', '73 Presisjonsarbeidere, kunsthåndverkere, grafiske arbeidere mv.', 41200, 46930),
  ('74', '74 Elektrikere, elektronikere mv.', 47270, 55060),
  ('75', '75 Andre håndverkspregede yrker', 40590, 47740),
  ('81', '81 Prosess- og maskinoperatører', 42010, 48910),
  ('82', '82 Montører', 43810, 48950),
  ('83', '83 Transportarbeidere og operatører av mobile maskiner mv.', 43210, 48220),
  ('91', '91 Renholdere mv.', 38410, 41150),
  ('92', '92 Hjelpearbeidere i jordbruk, skogbruk og fiske', 31030, 39280),
  ('93', '93 Hjelpearbeidere i bergverk, industri, bygg og anlegg og transport', 40940, 46580),
  ('94', '94 Kjøkkenassistenter', 34550, 38140),
  ('95', '95 Reklamedistributører mv.', 39700, 44040),
  ('96', '96 Renovasjons- og gjenvinningsarbeidere mv.', 39060, 44100)
) as v(occupation, label, p25, median)
on conflict (country, region, occupation) do nothing;

insert into public.wage_estimates
  (country, region, occupation, occupation_label, p25, median, currency, period, year, source_url, source_name)
select 'SE', '', v.occupation, v.label, v.p25, v.median, 'SEK', 'month', 2025,
  'https://www.statistikdatabasen.scb.se/pxweb/sv/ssd/START__AM__AM0110__AM0110B/LoneSpridSektorYrkAN/',
  'urzędu statystycznego Szwecji (SCB, 2025)'
from (values
  ('112', '112 Verkställande direktörer m.fl.', 53600, 68400),
  ('121', '121 Ekonomi- och finanschefer', 54000, 69600),
  ('122', '122 Personal- och HR-chefer', 52000, 65300),
  ('123', '123 Förvaltnings- och planeringschefer', 56000, 69600),
  ('124', '124 Informations-, kommunikations- och PR-chefer', 53600, 68400),
  ('125', '125 Försäljnings- och marknadschefer', 55900, 70800),
  ('129', '129 Övriga administrations- och servicechefer', 47500, 59800),
  ('131', '131 IT-chefer', 62300, 73200),
  ('132', '132 Inköps-, logistik- och transportchefer', 46800, 58700),
  ('133', '133 Forsknings- och utvecklingschefer', 65700, 80200),
  ('134', '134 Chefer inom arkitekt- och ingenjörsverksamhet', 59100, 67500),
  ('135', '135 Fastighets- och förvaltningschefer', 50200, 56000),
  ('136', '136 Driftchefer inom bygg, anläggning och gruva', 50000, 60000),
  ('137', '137 Produktionschefer inom tillverkning', 49000, 57900),
  ('138', '138 Förvaltare inom skogsbruk och lantbruk m.fl.', 46000, 56800),
  ('141', '141 Chefer inom grund- och gymnasieskola samt vuxenutbildning', 55200, 60600),
  ('142', '142 Chefer inom förskoleverksamhet', 48400, 54700),
  ('151', '151 Chefer inom hälso- och sjukvård', 51400, 58000),
  ('152', '152 Chefer inom socialt och kurativt arbete', 48500, 55400),
  ('153', '153 Chefer inom äldreomsorg', 48500, 52600),
  ('154', '154 Chefer och ledare inom trossamfund', 63300, 69800),
  ('159', '159 Övriga chefer inom samhällsservice', 50800, 57300),
  ('161', '161 Chefer inom bank, finans och försäkring', 63800, 86500),
  ('171', '171 Hotell- och konferenschefer', 40600, 43000),
  ('172', '172 Restaurang- och kökschefer', 32400, 39000),
  ('173', '173 Chefer inom handel', 42100, 49000),
  ('174', '174 Chefer inom friskvård, sport och fritid', 36800, 42900),
  ('179', '179 Chefer inom övrig servicenäring', 39800, 47000),
  ('211', '211 Fysiker och kemister m.fl.', 43500, 50000),
  ('212', '212 Matematiker, aktuarier och statistiker', 46200, 54400),
  ('213', '213 Biologer, farmakologer och specialister inom lant- och skogsbruk m.fl.', 40400, 46300),
  ('214', '214 Civilingenjörsyrken', 46200, 53900),
  ('216', '216 Arkitekter och lantmätare', 42800, 49100),
  ('217', '217 Designer och formgivare', 40000, 46900),
  ('218', '218 Specialister inom miljö- och hälsoskydd', 40000, 45000),
  ('221', '221 Läkare', 55000, 85400),
  ('222', '222 Sjuksköterskor', 40400, 45100),
  ('223', '223 Sjuksköterskor (fortsättning)', 42800, 46200),
  ('224', '224 Psykologer och psykoterapeuter', 43900, 48400),
  ('225', '225 Veterinärer', 46400, 53000),
  ('226', '226 Tandläkare', 44000, 53600),
  ('227', '227 Naprapater, sjukgymnaster och arbetsterapeuter m.fl.', 36200, 40000),
  ('228', '228 Andra specialister inom hälso- och sjukvård', 38000, 43000),
  ('231', '231 Universitets- och högskollärare', 36400, 47300),
  ('232', '232 Lärare i yrkesämnen', 40000, 43000),
  ('233', '233 Gymnasielärare', 40900, 44200),
  ('234', '234 Grundskollärare, fritidspedagoger och förskollärare', 36000, 40000),
  ('235', '235 Andra pedagoger med teoretisk specialistkompetens', 37100, 42500),
  ('241', '241 Revisorer, finansanalytiker och fondförvaltare m.fl.', 45000, 54500),
  ('242', '242 Organisationsutvecklare, utredare och HR-specialister m.fl.', 41600, 49000),
  ('243', '243 Marknadsförare och informatörer m.fl.', 41100, 49000),
  ('251', '251 IT-arkitekter, systemutvecklare och testledare m.fl.', 46100, 53900),
  ('261', '261 Jurister', 45000, 57100),
  ('262', '262 Museiintendenter och bibliotekarier m.fl.', 36200, 39300),
  ('264', '264 Författare, journalister och tolkar m.fl.', 36600, 42700),
  ('265', '265 Konstnärer, musiker och skådespelare m.fl.', 39200, 41800),
  ('266', '266 Socialsekreterare och kuratorer m.fl.', 37500, 40500),
  ('267', '267 Präster och diakoner', 44200, 48600),
  ('311', '311 Ingenjörer och tekniker', 40600, 47000),
  ('312', '312 Arbetsledare inom bygg och tillverkning m.m.', 43600, 49100),
  ('315', '315 Piloter, fartygs- och maskinbefäl m.fl.', 49200, 59400),
  ('321', '321 Biomedicinska analytiker, tandtekniker och laboratorieingenjörer m.fl.', 35600, 40900),
  ('324', '324 Djursjukskötare m.fl.', 30000, 33500),
  ('325', '325 Tandhygienister', 38000, 42200),
  ('331', '331 Banktjänstemän och redovisningsekonomer m.fl.', 37300, 44100),
  ('332', '332 Försäkringsrådgivare, företagssäljare och inköpare m.fl.', 39200, 48000),
  ('333', '333 Förmedlare m.fl.', 35400, 39900),
  ('334', '334 Juristsekreterare, chefssekreterare och institutionssekreterare m.fl.', 35000, 41000),
  ('335', '335 Skatte- och socialförsäkringshandläggare m.fl.', 34100, 37700),
  ('336', '336 Poliser', 38300, 43300),
  ('341', '341 Behandlingsassistenter och pastorer', 33000, 36200),
  ('342', '342 Idrottsutövare och fritidsledare m.fl.', 29200, 33400),
  ('343', '343 Fotografer, dekoratörer och underhållningsartister m.fl.', 30000, 35200),
  ('344', '344 Trafiklärare och instruktörer', 30200, 38400),
  ('345', '345 Köksmästare och souschefer', 37300, 39800),
  ('351', '351 Drift-, support- och nätverkstekniker m.fl.', 35800, 42500),
  ('352', '352 Bild-, ljud- och ljustekniker m.fl.', 32000, 38700),
  ('411', '411 Kontorsassistenter och sekreterare', 32100, 36000),
  ('421', '421 Croupierer och inkasserare', 30700, 33100),
  ('422', '422 Resesäljare, kundtjänstpersonal och receptionister m.fl.', 27700, 31500),
  ('432', '432 Lagerpersonal och transportledare m.fl.', 31200, 34300),
  ('441', '441 Biblioteks- och arkivassistenter m.fl.', 28100, 30900),
  ('442', '442 Brevbärare och postterminalarbetare', 27200, 29500),
  ('443', '443 Förtroendevalda', 32500, 35400),
  ('511', '511 Kabinpersonal, tågmästare och guider m.fl.', 31800, 35300),
  ('512', '512 Kockar och kallskänkor', 30200, 32200),
  ('513', '513 Hovmästare, servitörer och bartendrar', 28000, 30400),
  ('514', '514 Skönhets- och kroppsterapeuter', 26500, 32000),
  ('515', '515 Städledare och fastighetsskötare m.fl.', 30300, 33200),
  ('516', '516 Övrig servicepersonal', 30100, 32700),
  ('522', '522 Butikspersonal', 29800, 33200),
  ('523', '523 Kassapersonal m.fl.', 25900, 29300),
  ('524', '524 Eventsäljare och telefonförsäljare m.fl.', 26000, 30900),
  ('531', '531 Barnskötare och elevassistenter m.fl.', 25900, 28400),
  ('532', '532 Undersköterskor', 31200, 33700),
  ('533', '533 Vårdbiträden', 26900, 29100),
  ('534', '534 Skötare, vårdare och personliga assistenter m.fl.', 29300, 32400),
  ('535', '535 Tandsköterskor', 30000, 33300),
  ('541', '541 Andra bevaknings- och säkerhetsyrken', 33100, 35200),
  ('611', '611 Växtodlare inom jordbruk och trädgård', 28000, 30700),
  ('612', '612 Djuruppfödare och djurskötare', 25000, 28400),
  ('613', '613 Växtodlare och djuruppfödare, blandad drift', 25900, 27300),
  ('621', '621 Skogsarbetare', 28600, 32600),
  ('711', '711 Snickare, murare och anläggningsarbetare', 37000, 40300),
  ('712', '712 Takmontörer, golvläggare och VVS-montörer m.fl.', 39200, 42600),
  ('713', '713 Målare, lackerare och skorstensfejare m.fl.', 34300, 37500),
  ('721', '721 Gjutare, svetsare och plåtslagare m.fl.', 34000, 37600),
  ('722', '722 Smeder och verktygsmakare m.fl.', 32000, 35500),
  ('723', '723 Fordonsmekaniker och reparatörer m.fl.', 33000, 37200),
  ('731', '731 Finmekaniker och konsthantverkare m.fl.', 31800, 36800),
  ('732', '732 Prepresstekniker, tryckare och bokbindare m.fl.', 29500, 33800),
  ('741', '741 Installations- och industrielektriker m.fl.', 35900, 40200),
  ('752', '752 Ytbehandlare, trä och möbelsnickare m.fl.', 32000, 34400),
  ('753', '753 Skräddare, tapetserare och läderhantverkare m.fl.', 29000, 32300),
  ('761', '761 Slaktare, bagare och livsmedelsförädlare m.fl.', 29800, 31600),
  ('811', '811 Malmförädlingsyrken och brunnsborrare m.fl.', 36800, 42100),
  ('812', '812 Process- och maskinoperatörer, vid stål- och metallverk', 35600, 39800),
  ('813', '813 Maskinoperatörer, kemiska och farmaceutiska produkter m.m.', 35000, 40100),
  ('814', '814 Maskinoperatörer, gummi-, plast- och pappersvaruindustri', 31100, 34400),
  ('815', '815 Maskinoperatörer, textil-, tvätt- och läderindustri m.m.', 26600, 29200),
  ('816', '816 Maskinoperatörer, livsmedelsindustri', 30000, 33200),
  ('817', '817 Processoperatörer, trä- och pappersindustri', 36100, 40400),
  ('818', '818 Andra process- och maskinoperatörer', 31400, 34700),
  ('819', '819 Drifttekniker och processövervakare', 35600, 39500),
  ('821', '821 Montörer', 30700, 34000),
  ('831', '831 Lokförare och bangårdspersonal', 40100, 44800),
  ('832', '832 Bil-, motorcykel och cykelförare', 28000, 30500),
  ('833', '833 Lastbils- och bussförare', 32200, 33700),
  ('834', '834 Maskinförare', 32900, 35700),
  ('835', '835 Matroser och jungmän m.fl.', 30900, 37400),
  ('911', '911 Städare och hemservicepersonal m.fl.', 26200, 28400),
  ('912', '912 Tvättare, fönsterputsare och övriga rengöringsarbetare', 27600, 30300),
  ('921', '921 Bärplockare och plantörer m.fl.', 25600, 27600),
  ('931', '931 Grovarbetare inom bygg och anläggning', 34900, 39400),
  ('932', '932 Handpaketerare och andra fabriksarbetare', 29100, 31000),
  ('933', '933 Hamnarbetare och ramppersonal m.fl.', 27700, 31500),
  ('941', '941 Snabbmatspersonal, köks- och restaurangbiträden m.fl.', 26000, 28200),
  ('961', '961 Återvinningsarbetare', 31800, 33600),
  ('962', '962 Tidningsdistributörer, vaktmästare och övriga servicearbetare', 26400, 27500)
) as v(occupation, label, p25, median)
on conflict (country, region, occupation) do nothing;

-- Zajawki: źródło szacunku (min_wage_source) dla dopisku na karcie.
drop function if exists public.public_teasers(int);
create function public.public_teasers(max_rows int default 60)
returns table (
  id uuid, title text, country text, city text, salary_min numeric, salary_max numeric,
  salary_currency text, salary_period text, salary_type text, accommodation text,
  accommodation_cost numeric, accommodation_currency text, accommodation_cost_period text,
  published_at timestamptz, pay_score numeric, experience_level text, category text,
  min_wage_amount numeric, min_wage_currency text, min_wage_period text,
  min_wage_max numeric, min_wage_estimate boolean, min_wage_source text
)
language sql stable security definer set search_path = ''
as $$
  select j.id,
         coalesce(case when j.title_tr ->> 'src' = j.title then j.title_tr ->> 'pl' end, j.title),
         j.country, j.city, j.salary_min, j.salary_max, j.salary_currency, j.salary_period,
         j.salary_type, j.accommodation, j.accommodation_cost, j.accommodation_currency,
         j.accommodation_cost_period, j.published_at, j.pay_score, j.experience_level, j.category,
         case when j.salary_min is null then coalesce(w.amount, e.p25) end,
         case when j.salary_min is null then coalesce(w.currency, e.currency) end,
         case when j.salary_min is null then coalesce(w.period, e.period) end,
         case when j.salary_min is null and w.amount is null then e.median end,
         j.salary_min is null and w.amount is null and e.p25 is not null,
         case when j.salary_min is null and w.amount is null then e.source_name end
  from public.jobs j
  left join lateral (
    select m.amount, m.currency, m.period from public.sector_min_wages m
    where m.country = j.country and m.category = j.category and m.is_active
      and m.region in ('', coalesce(j.region, ''))
    order by m.region desc
    limit 1
  ) w on true
  left join lateral (
    select x.p25, x.median, x.currency, x.period, x.source_name from public.wage_estimates x
    where x.country = j.country and x.occupation = j.occupation and x.is_active
      and x.region in ('', coalesce(j.region, ''))
    order by x.region desc
    limit 1
  ) e on true
  where j.review_status = 'approved' and j.segment = 'basic'
  order by case j.experience_level when 'none' then 0 when 'some' then 1 else 2 end,
           j.monthly_pln desc nulls last, j.pay_score desc nulls last, j.published_at desc nulls last
  limit least(greatest(max_rows, 1), 200)
$$;
grant execute on function public.public_teasers(int) to anon, authenticated;
