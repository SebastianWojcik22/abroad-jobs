import { describe, expect, it } from 'vitest';
import { cityLabel, cleanTitle, displayEmployer, displayTitle, placeLine } from './title';

const cases: [string, string][] = [
  ['Frezer CNC – praca na 2 zmiany (Niemcy) (m / k / n)', 'Frezer CNC – praca na 2 zmiany'],
  ['Lakiernik proszkowy (Niemcy) (m / k / n) (m / k / n)', 'Lakiernik proszkowy'],
  [
    'Monter konstrukcji stalowych –  praca z rysunkiem technicznym (Holandia) (m/k/n) (m / k / n)',
    'Monter konstrukcji stalowych – praca z rysunkiem technicznym',
  ],
  ['Elektryk  – praca od stycznia 2027 r. ! (Islandia) (m / k / n)', 'Elektryk – praca od stycznia 2027 r.'],
  ['Kierowca C+E /  C1+E (Niemcy) (m / k / n)', 'Kierowca C+E / C1+E'],
  ['Opiekun/ka osób starszych z zamieszkaniem (Belgia) (m / k / n)', 'Opiekun/ka osób starszych z zamieszkaniem'],
  ['Frezer CNC (K/M), 3000 € brutto/msc, Bad Endorf, Niemcy', 'Frezer CNC'],
  [
    'Również dla par! Order Picker (K/M), 14,99€ – 26,23€ brutto/h, Schiedam, Holandia',
    'Również dla par! Order Picker',
  ],
  ['Operator CNC – Frezer CNC (K/M), od 3200 € brutto/mies., Berlin, Niemcy', 'Operator CNC – Frezer CNC'],
  [
    'Specjalista ds. obróbki i wykańczania betonu (K/M), 600€-650€ netto/ tydz,Veghel, Holandia',
    'Specjalista ds. obróbki i wykańczania betonu',
  ],
  ['Pracownik produkcji – dział kabli (K/M) 16,87 € brutto/h, Evergem, Belgia', 'Pracownik produkcji – dział kabli'],
  [
    'Operator maszyn pakujących (K/M), (chłodnia/mroźnia), 17€-19€ brutto/h, Dendermonde, Belgia',
    'Operator maszyn pakujących (chłodnia/mroźnia)',
  ],
  ['Operator wózka reach truck (K/M) (mroźnia), 17,43€+10%, Evergem, Belgia', 'Operator wózka reach truck (mroźnia)'],
  [
    'Technik Utrzymania Ruchu – Elektromechanik (K/M), 21–24+ € brutto/h, Sint-Lievens-Houtem, Belgia',
    'Technik Utrzymania Ruchu – Elektromechanik',
  ],
  ['Układacz podłóg (K/M), ok. 3.000 € netto/msc, Königsbronn i okolice, Niemcy', 'Układacz podłóg'],
  [
    'Monter (K/M)  (montaż wewnętrzny transformatorów), ok. 3,813€ brutto/ msc, Nijmegen, Holandia',
    'Monter (montaż wewnętrzny transformatorów)',
  ],
  ['Frezer CNC (K/M), 18-22 € netto/h, okolice Eindhoven, Holandia', 'Frezer CNC'],
  ['TOKARZ-FREZER konwencjonalny (K/M), 17€-20€ netto/n, Etten-Leur, Holandia', 'Tokarz-frezer konwencjonalny'],
  [
    'Operator CNC (K/M) (prasa krawędziowa/maszyna laserowa), Gingen an der Fils, Niemcy, bez j. niemieckiego',
    'Operator CNC (prasa krawędziowa/maszyna laserowa), bez j. niemieckiego',
  ],
  ['Asystent produkcji / Montaż (K/M), Selters / Siershahn / Ransbach-Baumbach, Niemcy', 'Asystent produkcji / Montaż'],
  ['Samodzielny pracownik budowlany, Stockach, Niemcy', 'Samodzielny pracownik budowlany'],
  ['Industrial Cleaner – Seafood Industry, Steigen, Norway', 'Industrial Cleaner – Seafood Industry'],
  ['Order picker (K/M), Gent, Belgia', 'Order picker'],
  ['Praca komisjoner na chłodni Neu Wulmstorf Niemcy', 'Komisjoner na chłodni Neu Wulmstorf'],
  ['Praca spawacz mag ślusarz Ulm Niemcy', 'Spawacz MAG ślusarz Ulm'],
  ['Praca hydraulik Niemcy 2027', 'Hydraulik'],
  ['Praca lakiernik przemysłowy Niemcy od zaraz', 'Lakiernik przemysłowy od zaraz'],
  ['Praca operator wypalarki plazmowej cnc Lienen Niemcy', 'Operator wypalarki plazmowej CNC Lienen'],
  ['Praca dekarz dachdecker Klagenfurt Austria', 'Dekarz dachdecker Klagenfurt'],
  ['ORDER PICKER – JUMBO HALA CIEPŁA – (M/K)', 'Order picker – jumbo hala ciepła'],
  ['VOICE PICKER (K/M) – PRACA W MAGAZYNIE SPOŻYWCZYM', 'Voice picker – praca w magazynie spożywczym'],
  ['PRACOWNIK MAGAZYNU (M/K) – DZIAŁ RECYKLING – LIDL ALMERE', 'Pracownik magazynu – dział recykling – Lidl Almere'],
  [
    'ZBIERACZ ZAMÓWIEŃ Z WYKORZYSTANIEM WÓZKA EPT (M/K) – NEDCARGO',
    'Zbieracz zamówień z wykorzystaniem wózka EPT – Nedcargo',
  ],
  ['ZBIÓR PIECZAREK (M/K) – AGARICA B.V.', 'Zbiór pieczarek – Agarica B.V.'],
  ['OPERATOR WÓZKA REACH (M/K) – DHL WEERT', 'Operator wózka reach – DHL Weert'],
  ['ORDER PICKER K/M – GXO LOGISTICS', 'Order picker – GXO Logistics'],
  ['HOLANDIA — ORDER PICKER Z PRAWEM JAZDY (M/K)', 'Order picker z prawem jazdy'],
  [
    'KOORDYNATOR K/M PRACOWNIKÓW PRODUKCJI I ZAKWATEROWANIA – TUINDERIJ VERS',
    'Koordynator pracowników produkcji i zakwaterowania – Tuinderij Vers',
  ],
  ['Inżynier Elektryk  na budowie (K/M), Drezno, Niemcy', 'Inżynier Elektryk na budowie'],
  ['TECHNIK MRO (BRANŻA LOTNICZA) (M/K) – GKN FOKKER – NL', 'Technik MRO (branża lotnicza) – GKN Fokker – NL'],
  [
    'PRACOWNIK MAGAZYNU Z EPT (M/K) – PRZYJMOWANIE DOSTAW – NATURES PRIDE',
    'Pracownik magazynu z EPT – przyjmowanie dostaw – Natures Pride',
  ],
  ['PRACOWNIK MAGAZYNU (M/K) – LIDL ALMERE – RÓŻNE DZIAŁY', 'Pracownik magazynu – Lidl Almere – różne działy'],
  ['Praca spawacz Tig rzeźby artystyczne Frankfurt Niemcy', 'Spawacz TIG rzeźby artystyczne Frankfurt'],
  [
    'Praca kierowca zawodowy ce supermarkety Schwerin Lubeka Niemcy',
    'Kierowca zawodowy CE supermarkety Schwerin Lubeka',
  ],
  ['LEDIG STILLING SOM KIRKETJENER – 50 % FAST STILLING', 'Ledig stilling som kirketjener – 50 % fast stilling'],
  // bez zmian
  [
    'History Guide in Trondheim for Urban Vikings/Trondheim Kajakk',
    'History Guide in Trondheim for Urban Vikings/Trondheim Kajakk',
  ],
  ['Renholder i Kvam – 10–90 %', 'Renholder i Kvam – 10–90 %'],
  ['Spawacz MIG/MAG', 'Spawacz MIG/MAG'],
  ['Praca w magazynie', 'Praca w magazynie'],
  [
    'Kjører du truck og kran? Da er det deg vi vil snakke med!',
    'Kjører du truck og kran? Da er det deg vi vil snakke med!',
  ],
];

describe('displayTitle()', () => {
  it.each(cases)('%s', (raw, want) => expect(displayTitle(raw)).toBe(want));
  it('pusty tytuł', () => expect(displayTitle(null)).toBe(''));
  it('nie zostawia pustego wyniku', () => expect(displayTitle('(Niemcy) (m / k / n)')).toBe('(Niemcy) (m / k / n)'));
});

describe('placeLine()', () => {
  it('miasto, kraj', () => expect(placeLine('Berlin', 'Niemcy')).toBe('Berlin, Niemcy'));
  it('bez kodu pocztowego', () => expect(placeLine('78333 Stockach', 'Niemcy')).toBe('Stockach, Niemcy'));
  it('bez miasta', () => expect(placeLine(null, 'Belgia')).toBe('Belgia'));
  it('miasto = kraj', () => expect(placeLine('Holandia', 'Holandia')).toBe('Holandia'));
  it('kraj w nazwie miejsca', () => expect(placeLine('południowe Niemcy', 'Niemcy')).toBe('Południowe Niemcy'));
  it('wielka litera', () => expect(placeLine('różne lokalizacje', 'Holandia')).toBe('Różne lokalizacje, Holandia'));
});

describe('cleanTitle().place', () => {
  it('miasto z tytułu', () => expect(cleanTitle('Order picker (K/M), Gent, Belgia').place).toBe('Gent'));
  it('miasto po stawce', () =>
    expect(cleanTitle('Pomocnik przy montażu nagrobków (K/M), 3000 € netto/msc, Tettnang, Niemcy').place).toBe(
      'Tettnang',
    ));
  it('miasto + region', () => {
    const r = cleanTitle(
      'Pracownik Produkcji Konstrukcji Tarasowych (K/M) 15,69 € brutto/h, Weißenfels, Sachsen‑Anhalt, Niemcy',
    );
    expect(r).toEqual({
      title: 'Pracownik Produkcji Konstrukcji Tarasowych',
      place: 'Weißenfels, Sachsen‑Anhalt',
    });
  });
  it('nie bierze nazwy programu', () =>
    expect(
      cleanTitle('Planista na budowie (K/M), Primavera P6, 60 000–70 000 € brutto rocznie, Drezno, Niemcy'),
    ).toEqual({
      title: 'Planista na budowie, Primavera P6',
      place: 'Drezno',
    }));
  it('bez kraju – brak miejsca', () => expect(cleanTitle('Frezer CNC (Niemcy) (m / k / n)').place).toBeNull());
});

describe('displayEmployer()', () => {
  it('oznaczenie płci to nie firma', () => expect(displayEmployer('(M/K)')).toBeNull());
  it('„różne stanowiska” to nie firma', () => expect(displayEmployer('RÓŻNE STANOWISKA')).toBeNull());
  it('krzyk', () => expect(displayEmployer('LIDL ALMERE')).toBe('Lidl Almere'));
  it('skrót zostaje', () => expect(displayEmployer('NEDCARGO')).toBe('Nedcargo'));
  it('podwójne spacje', () =>
    expect(displayEmployer('Persona Mobile  Personaldienstleistungen GmbH')).toBe(
      'Persona Mobile Personaldienstleistungen GmbH',
    ));
  it('pusty', () => expect(displayEmployer(null)).toBeNull());
});

describe('cityLabel()', () => {
  it('miasto', () => expect(cityLabel('78333 Stockach', 'Niemcy')).toBe('Stockach'));
  it('sam kraj', () => expect(cityLabel('Holandia', 'Holandia')).toBeNull());
  it('pusto', () => expect(cityLabel(null, 'Belgia')).toBeNull());
  it('wielka litera', () => expect(cityLabel('różne lokalizacje', 'Holandia')).toBe('Różne lokalizacje'));
});
