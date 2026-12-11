import { describe, expect, it } from 'vitest';
import { parseDescription } from './description';

describe('parseDescription', () => {
  it('nowy format: nagłówki, punkty, akapity', () => {
    const b = parseDescription('Oferujemy:\n• stawka 17,58 EUR\n• zakwaterowanie\n\nOpis firmy.\n\nWymagania:\n• prawo jazdy B');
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
    const b = parseDescription(`Technik MRO (M/K) | Carriere\nStrona główna\nOferty pracy\n${t}\nJesteś doświadczonym technikiem.`, t);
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
      { type: 'kv', rows: [['Lokalizacja', 'Giessen'], ['Stawka', '16.52 € za godzinę']] },
      { type: 'h', text: 'Oferujemy' },
      { type: 'ul', items: ['umowę o pracę'] },
    ]);
  });
});

it('ostatnie pole tabelki przed nagłówkiem sekcji', () => {
  const b = parseDescription('Lokalizacja:\nGiessen\nDla par:\nNie\nNa czym polega praca\n– produkcja klejów');
  expect(b[0]).toEqual({ type: 'kv', rows: [['Lokalizacja', 'Giessen'], ['Dla par', 'Nie']] });
});
