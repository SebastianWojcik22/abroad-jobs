import { describe, expect, it } from 'vitest';
import { buildDigest, buildFacebook, buildPost, buildReel, categorize, shortDescription, type ContentJob } from './content';

const job: ContentJob = {
  id: 'j1',
  title: 'Operator/ operatorka wózka widłowego (M/K)',
  description:
    'Operator/ operatorka wózka widłowego (M/K)\nLokalizacja:\nBarneveld\nStawka:\n17.33 € za godzinę\nNa czym polega praca\nZakres obowiązków\n– załadunek i rozładunek',
  country: 'NL',
  city: 'Barneveld',
  start_date: '2026-12-07',
  seasonality: null,
  accommodation: 'paid',
  accommodation_cost: 129,
  accommodation_currency: 'EUR',
  accommodation_cost_period: 'week',
  salary: { min: 17.33, max: null, currency: 'EUR', period: 'hour', type: 'gross' },
  job_url: 'https://abpraca.pl/x',
  apply_url: 'https://abpraca.pl/x',
  source_name: 'AB Job Service (Holandia)',
  pay_score: 0.6,
};
const NL = { name_pl: 'Holandia', flag: '🇳🇱', hours_per_week: 40 };
const RATES = { EUR: 4.4673 };
const TPL = '{flag} {country} – {title} | {season} | {salary} | {accommodation} | {languages}';

describe('content', () => {
  it('kategorie', () => {
    expect(categorize(job)).toEqual(['accommodation', 'production']);
    expect(categorize({ ...job, title: 'Zbiór truskawek', description: '', accommodation: 'included' })).toContain('fruit');
  });
  it('post z liczbami z oferty, "ok." i datą kursu', () => {
    const p = buildPost(job, NL, RATES, '2026-11-27', TPL);
    expect(p.split('\n')[0]).toBe(
      '🇳🇱 Holandia – Operator/ operatorka wózka widłowego (M/K) | ok. 13 400 zł/mies. brutto | zakwaterowanie płatne (129 €/tydz.)',
    );
    expect(p).toContain('kursie NBP z 2026-11-27');
    expect(p).toContain('👉 Aplikuj: https://abpraca.pl/x');
    expect(p).toContain('Zakres obowiązków');
    expect(p).not.toContain('Lokalizacja:');
  });
  it('bez stawki: post bez liczb, rolka nie powstaje', () => {
    const noPay = { ...job, salary: { min: null, max: null, currency: null, period: null, type: null } };
    expect(buildPost(noPay, NL, RATES, null, TPL)).toContain('stawka do ustalenia');
    expect(buildReel(noPay, NL, RATES)).toBeNull();
  });
  it('rolka: 2 linijki z kwotą z oferty', () => {
    const r = buildReel(job, NL, RATES)!;
    expect(r.hook).toBe('Poszukiwani pracownicy: Operator/ operatorka wózka widłowego (Holandia)\nWynagrodzenie około 13 400 zł miesięcznie');
    expect(r.jobId).toBe('j1');
    expect(r.hashtags).toContain('#pracaholandia');
  });
  it('skrót opisu zaczyna od obowiązków', () => {
    expect(shortDescription(job.description).startsWith('Na czym polega praca')).toBe(true);
  });
});

describe('content po polsku', () => {
  it('post i rolka biorą polski tytuł i sprawdzony polski opis', () => {
    const pl = {
      ...job,
      title: 'Heftruckchauffeur',
      title_pl: 'Operator wózka widłowego',
      summary_pl: 'Praca na magazynie w Barneveld.',
      duties_pl: ['załadunek', 'rozładunek'],
      offer_pl: ['umowa na 6 miesięcy'],
    };
    const p = buildPost(pl, NL, RATES, '2026-11-27', TPL);
    expect(p.split('\n')[0]).toContain('Operator wózka widłowego');
    expect(p).not.toContain('Heftruckchauffeur');
    expect(p).toContain('Praca na magazynie w Barneveld.');
    expect(p).toContain('• załadunek');
    expect(p).toContain('Pracodawca oferuje:');
    expect(buildReel(pl, NL, RATES)!.hook).toContain('Operator wózka widłowego');
  });
});

describe('facebook i zestawienie', () => {
  const pl = { ...job, title_pl: 'Operator wózka widłowego', summary_pl: 'Magazyn w Barneveld.' };
  it('post FB: kwota z oferty i link do naszej strony, nie do źródła', () => {
    const p = buildFacebook(pl, NL, RATES, 'https://getbetterjob.eu')!;
    expect(p.text).toContain('ok. 13 400 zł miesięcznie');
    expect(p.text).toContain('https://getbetterjob.eu/pl');
    expect(p.text).not.toContain('abpraca.pl');
    expect(p.jobId).toBe('j1');
  });
  it('bez stawki w ofercie nie ma posta ani linijki w zestawieniu', () => {
    const noPay = { ...pl, id: 'j2', salary: { min: null, max: null, currency: null, period: null, type: null } };
    expect(buildFacebook(noPay, NL, RATES, 'https://x')).toBeNull();
    const d = buildDigest([noPay, pl], () => NL, RATES, 'https://x')!;
    expect(d.jobIds).toEqual(['j1']);
    expect(d.text).toContain('1. 🇳🇱 Operator wózka widłowego – ok. 13 400 zł/mies.');
  });
});
