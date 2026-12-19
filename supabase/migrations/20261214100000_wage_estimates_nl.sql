-- Szacunek stawki (D17) dla Holandii: CBS StatLine, tabela 86355NED „Werknemers; uurloon en beroep”,
-- rok 2025 (dane ostateczne z 30.10.2026), bruto uurloon: 25e percentiel i mediaan, grupy zawodów BRC 2014
-- (beroepssegment, 3 cyfry; BRC jest zbudowana z ISCO-08). Stawka godzinowa brutto, cały kraj (region '').
-- CBS liczy pracowników od 15 lat, więc w zawodach z wieloma młodymi pracownikami 25. centyl leży poniżej
-- ustawowej płacy minimalnej dla dorosłych (14,99 €/h od 1.07.2026). Takich grup nie wpisujemy, żeby szacunek
-- nie sugerował stawki niższej niż minimum (pominięte: 033 P25 13.8 < 14.99, 051 brak danych, 055 brak danych, 092 brak danych, 111 P25 14.4 < 14.99, 122 P25 7.2 < 14.99, 131 zawód nieznany).
-- Odczyt OData API CBS 2026-12-14.
insert into public.wage_estimates
  (country, region, occupation, occupation_label, p25, median, currency, period, year, source_url, source_label)
select 'NL', '', v.occupation, v.label, v.p25, v.median, 'EUR', 'hour', 2025,
  'https://www.cbs.nl/nl-nl/cijfers/detail/86355NED', 'urzędu statystycznego Holandii (CBS, 2025), cały kraj'
from (values
  ('011', '011 Docenten: Dit beroepssegment omvat de leerkrachten basisonderwijs, docenten algemene vakken en docenten beroepsgerichte vakken secundair onderwijs, do', 28.8, 37.6),
  ('012', '012 Sportinstructeurs: Dit beroepssegment omvat de sportbeoefenaren, -trainers en fitnessinstructeurs', 16.6, 19.0),
  ('013', '013 (Pedagogisch) medewerkers kinderopvang en onderwijsassistenten: Dit beroepssegment omvat de kinderverzorgers en onderwijsassistenten.', 20.3, 22.9),
  ('021', '021 Auteurs en kunstenaars: Dit beroepssegment omvat de bibliothecarissen en conservatoren, auteurs en taalkundigen, journalisten en beeldend en uitvoeren', 24.5, 31.4),
  ('022', '022 Vakspecialisten op artistiek en cultureel gebied: Dit beroepssegment omvat de grafisch vormgevers en productontwerpers, fotografen en interieurontwerp', 19.8, 26.2),
  ('031', '031 Adviseurs marketing, public relations en sales: Dit beroepssegment omvat de specialisten marketing, sales en public relations', 24.7, 33.0),
  ('032', '032 Accountmanagers retail en inkopers: Dit beroepssegment omvat de inkopers en verkopers en commissionairs.', 24.7, 31.9),
  ('041', '041 Specialisten bedrijfsbeheer en administratie: Dit beroepssegment omvat de accountants en de financieel specialisten en economen, de bedrijfskundigen e', 29.5, 37.7),
  ('042', '042 Vakspecialisten bedrijfsbeheer en administratie: Dit beroepssegment omvat de boekhouders, zakelijke dienstverleners en de directiesecretaresses', 23.4, 28.4),
  ('043', '043 Administratief personeel: Dit beroepssegment omvat de administratief medewerkers, kassiers en baliemedewerkers bank, incassomedewerkers, bookmakers, c', 19.6, 24.2),
  ('052', '052 Managers op administratief en commercieel gebied: Dit beroepssegment omvat de managers zakelijke en administratieve dienstverlening en de managers ver', 36.2, 48.1),
  ('053', '053 Managers productie en gespecialiseerde dienstverlening: Dit beroepssegment omvat de managers productie, managers logistiek, managers ICT, managers zor', 34.8, 44.6),
  ('054', '054 Managers horeca, detailhandel en overige diensten: Dit beroepssegment omvat de managers horeca, managers detail- en groothandel en managers commerciël', 21.3, 27.2),
  ('061', '061 Overheidsambtenaren en -bestuurders: Dit beroepssegment omvat de overheidsbestuurders en overheidsambtenaren', 27.9, 34.8),
  ('062', '062 Juristen: Dit beroepssegment omvat de advocaten en rechters en overige juristen', 27.6, 38.2),
  ('063', '063 Beveiligingswerkers: Dit beroepssegment omvat de politie-inspecteurs, politie en brandweer, beveiligingspersoneel en militaire beroepen', 22.2, 27.2),
  ('071', '071 Ingenieurs en onderzoekers wis-, natuur- en technische wetenschappen: Dit beroepssegment omvat de biologen en natuurwetenschappers en ingenieurs', 26.5, 34.5),
  ('072', '072 Vakspecialisten natuur en techniek: Dit beroepssegment omvat de technici bouwkunde en natuur, productieleiders industrie en bouw en procesoperators', 24.8, 30.7),
  ('073', '073 Bouwarbeiders: Dit beroepssegment omvat de bouwarbeiders, timmerlieden, schilders, behangers en metaalspuiters, loodgieters en pijpfitters', 19.7, 24.9),
  ('074', '074 Metaalarbeiders, machinemonteurs: Dit beroepssegment omvat de metaalarbeiders en machinemonteurs', 19.8, 24.3),
  ('075', '075 Voedselverwerkende beroepen en overige ambachten: Dit beroepssegment omvat de voedselverwerkende beroepen, meubelmakers, kleermakers en stoffeerder, d', 17.2, 20.2),
  ('076', '076 Elektriciens en elektromonteurs: Deze beroepsgroep omvat de installateurs en reparateurs van elektrische, elektronische en telecommunicatie apparatuur', 20.5, 25.1),
  ('077', '077 Machine operators en assemblagemedewerkers: Dit beroepssegment omvat de operators van productiemachines en assemblagemedewerkers.', 18.2, 21.9),
  ('078', '078 Hulpkrachten industrie en bouw: Deze beroepsgroep omvat de bouwvakhulpen, hulparbeiders weg- en waterbouw, puinruimers, wegwerkers, grondwerkers, inpa', 16.1, 17.2),
  ('081', '081 Specialisten ICT: Dit beroepssegment omvat de software- applicatieontwikkelaars, databank- en netwerkspecialisten', 28.6, 36.0),
  ('082', '082 Vakspecialisten ICT: Dit beroepssegment omvat de medewerkers en technici gebruikersondersteuning ICT, radio- en televisietechnici', 20.1, 25.2),
  ('091', '091 Tuinders, akkerbouwers en veetelers: Dit beroepssegment omvat de tuinders, akkerbouwers en veetelers', 16.8, 19.3),
  ('101', '101 Artsen, therapeuten en gespecialiseerd verpleegkundigen: Dit beroepssegment omvat de artsen, gespecialiseerd verpleegkundigen, fysiotherapeuten en ove', 30.4, 35.4),
  ('102', '102 Specialisten op maatschappelijk gebied: Dit beroepssegment omvat de maatschappelijk werkers, specialisten sociale hulpverlening, psychologen, sociolog', 28.5, 33.8),
  ('103', '103 Vakspecialisten gezondheidszorg: Dit beroepssegment omvat de laboranten, apothekersassistenten, verpleegkundige mbo-niveau, medisch praktijkassistente', 23.5, 27.6),
  ('104', '104 Sociaal werkers, groeps- en woonbegeleiders: Dit beroepssegment omvat de notarieel en juridisch assistenten, deurwaarders, sociaal werkers, groeps- en', 23.6, 27.2),
  ('105', '105 Verzorgenden: Dit beroepssegment omvat het verzorgend personeel in de gezondheidszorg', 21.8, 25.5),
  ('112', '112 Schoonmakers en keukenhulpen: Dit beroepssegment omvat de schoonmakers en keukenhulpen', 15.9, 18.1),
  ('121', '121 Bestuurders voertuigen en bedieners mobiele machines: Dit beroepssegment omvat de dek officieren, piloten, chauffeurs personenvervoer en bestelwagens,', 18.6, 22.2)
) as v(occupation, label, p25, median)
on conflict (country, region, occupation) do nothing;
