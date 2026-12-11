import { describe, expect, it } from 'vitest';
import { parseDescription } from './description';

describe('parseDescription', () => {
  it('nowy format: nagłówki, punkty, akapity', () => {
    const b = parseDescription(
      'Oferujemy:\n• stawka 17,58 EUR\n• zakwaterowanie\n\nOpis firmy.\n\nWymagania:\n• prawo jazdy B',
    );
    expect(b).toEqual([
      { type: 'h', text: 'Oferujemy' },
      { type: 'ul', items: ['stawka 17,58 EUR', 'zakwaterowanie'] },
      { type: 'p', text: 'Opis firmy.' },
      { type: 'h', text: 'Wymagania' },
      { type: 'ul', items: ['prawo jazdy B'] },
    ]);
  });

  it('stary format: krótkie linie pod nagłówkiem to lista', () => {
    const b = parseDescription('Oferujemy:\numowa o pracę\nzakwaterowanie\nWymagania:\nprawo jazdy B');
    expect(b).toEqual([
      { type: 'h', text: 'Oferujemy' },
      { type: 'ul', items: ['umowa o pracę', 'zakwaterowanie'] },
      { type: 'h', text: 'Wymagania' },
      { type: 'ul', items: ['prawo jazdy B'] },
    ]);
  });

  it('usuwa okruszki strony źródłowej', () => {
    const t = 'TECHNIK MRO (M/K)';
    const b = parseDescription(
      `Technik MRO (M/K) | Carriere\nStrona główna\nOferty pracy\n${t}\nJesteś doświadczonym technikiem.`,
      t,
    );
    expect(b).toEqual([{ type: 'p', text: 'Jesteś doświadczonym technikiem.' }]);
  });
});

describe('parseDescription – pola i śmieci', () => {
  it('etykieta + wartość jako tabelka, okruszki i kontakt usunięte', () => {
    const t = 'Kierowca C, Zürich';
    const b = parseDescription(
      `${t} | Gastamo Agencja Pracy\n${t}\nHRC/2612/2633\n8050 Zürich\n08.12.2026\nGastamo Job Service\n[kontakt w oryginale ogłoszenia]\nhttps://gastamo.pl/\n-->\nLokalizacja:\nGiessen\nStawka:\n16.52 € za godzinę\nOferujemy:\numowę o pracę`,
      t,
      'Gastamo Job Service',
    );
    expect(b).toEqual([
      {
        type: 'kv',
        rows: [
          ['Lokalizacja', 'Giessen'],
          ['Stawka', '16.52 € za godzinę'],
        ],
      },
      { type: 'h', text: 'Oferujemy' },
      { type: 'ul', items: ['umowę o pracę'] },
    ]);
  });
});

it('ostatnie pole tabelki przed nagłówkiem sekcji', () => {
  const b = parseDescription('Lokalizacja:\nGiessen\nDla par:\nNie\nNa czym polega praca\n– produkcja klejów');
  expect(b[0]).toEqual({
    type: 'kv',
    rows: [
      ['Lokalizacja', 'Giessen'],
      ['Dla par', 'Nie'],
    ],
  });
});

it('emotki, komentarze HTML i reklamy na końcu znikają', () => {
  const b = parseDescription(
    '⚡ Oferta w pigułce\n= idealny dla LLM -->\nPraca w Niemczech.\nSzukasz innych ofert pracy? Sprawdź blog\nCoś dalej',
  );
  expect(b).toEqual([
    { type: 'p', text: 'Oferta w pigułce' },
    { type: 'p', text: 'Praca w Niemczech.' },
  ]);
});

it('stary format: nagłówek bez dwukropka i punkty z przecinkami', () => {
  const b = parseDescription(
    'Zakres obowiązków\nkoordynacja montażu,\nanaliza rysunków,\nPoszukiwane kompetencje\ndoświadczenie w CNC,\n💶\nOpcja 1 – 17,71 €',
  );
  expect(b.slice(0, 4)).toEqual([
    { type: 'h', text: 'Zakres obowiązków' },
    { type: 'ul', items: ['koordynacja montażu,', 'analiza rysunków,'] },
    { type: 'h', text: 'Poszukiwane kompetencje' },
    { type: 'ul', items: ['doświadczenie w CNC,', 'Opcja 1 – 17,71 €'] },
  ]);
});

it('stary zapis: zdania urwane na pogrubieniu są sklejane', () => {
  const b = parseDescription(
    'Oferta pracy w Niemczech.\nPracodawca zapewnia\nbezpłatne zakwaterowanie\n. Wymagane doświadczenie, gotowość do pracy w\nsystemie trzyzmianowym\n, język niemiecki.',
  );
  expect(b).toEqual([
    { type: 'p', text: 'Oferta pracy w Niemczech.' },
    {
      type: 'p',
      text: 'Pracodawca zapewnia bezpłatne zakwaterowanie. Wymagane doświadczenie, gotowość do pracy w systemie trzyzmianowym, język niemiecki.',
    },
  ]);
});

it('stary zapis: seria linii z małej litery to lista, nie akapit', () => {
  const b = parseDescription(
    'Opis projektu na 2 lata.\nopracowywanie harmonogramów\nustalanie kamieni milowych\nwspółpraca z zespołami\nKoniec.',
  );
  expect(b).toEqual([
    { type: 'p', text: 'Opis projektu na 2 lata.' },
    { type: 'ul', items: ['opracowywanie harmonogramów', 'ustalanie kamieni milowych', 'współpraca z zespołami'] },
    { type: 'p', text: 'Koniec.' },
  ]);
});

it('stary zapis: nazwa urwana po pogrubieniu nie staje się nagłówkiem', () => {
  const b = parseDescription(
    'Wymagania\nwykształcenie techniczne\npraktyczna znajomość programu\nPrimavera P6\ndoświadczenie w harmonogramach\ndobra znajomość Excel',
  );
  expect(b).toEqual([
    { type: 'h', text: 'Wymagania' },
    {
      type: 'ul',
      items: [
        'wykształcenie techniczne',
        'praktyczna znajomość programu Primavera P6',
        'doświadczenie w harmonogramach',
        'dobra znajomość Excel',
      ],
    },
  ]);
});
