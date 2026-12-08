# Szwajcaria – skąd brać sprawdzone oferty

Stan: 2026-12-08. W bazie są tylko 2 oferty z CH (Gastamo).

## Zasada bezpieczeństwa (filtr na scamy)
- W Szwajcarii **zakazany jest leasing pracowników z zagranicy** (Personalverleih aus dem Ausland, AVG art. 12 ust. 2).
  Oferta „umowa z polską agencją pracy tymczasowej, praca w Szwajcarii” = czerwona flaga.
- Legalne drogi:
  1. **Umowa bezpośrednio ze szwajcarskim pracodawcą** (hotel, firma budowlana, rolnik).
  2. **Szwajcarska agencja z licencją SECO** na rekrutację z zagranicy (rejestr: https://www.avg-seco.admin.ch).
  3. **Polska firma delegująca swoich pracowników** na konkretny kontrakt (delegowanie, max 90 dni/rok bez pozwolenia).
  4. Polska agencja z wpisem KRAZ, która **tylko pośredniczy** (umowę podpisujesz ze szwajcarskim pracodawcą).

## Źródła
| Źródło | Status | Uwagi |
|---|---|---|
| Job-Room / arbeit.swiss (SECO, oficjalny urząd pracy) | ⏳ trzeba wysłać wniosek o dostęp | Wszystkie oferty z obowiązkiem zgłaszania (Stellenmeldepflicht). Brak publicznego API, a regulamin nie pozwala na scrapowanie. |
| EURES (oferty CH) | ❌ brak publicznego API | |
| jobs.ch, jobup.ch, Indeed CH | ❌ regulamin zabrania pobierania | |
| Strony kariery hoteli i firm (Sunstar, Bürgenstock, Andermatt, Aldi Suisse) | 🔍 sprawdzone | Brak otwartych feedów (Umantis, SuccessFactors, bez danych JobPosting). Do ręcznego dodawania przez „Dodaj ofertę ręcznie”. |
| Gastamo (KRAZ) | ✅ działa | Pojedyncze oferty CH. |

## Wniosek do SECO (do wysłania przez właściciela)
Gdzie: formularz „Kontakt” na www.arbeit.swiss (dział Job-Room). Adresu e-mail nie potwierdziłem, więc użyj formularza.

**Betreff:** Anfrage Zugang zu Stelleninseraten Job-Room (Schnittstelle / Datenexport)

> Guten Tag
>
> Ich betreibe in Polen einen Informationsdienst, der polnischsprachigen Arbeitnehmenden aus der EU legale, geprüfte
> Stellenangebote im Ausland zeigt (keine Arbeitsvermittlung, keine Gebühren von Stellensuchenden). Wir möchten öffentliche
> Stelleninserate aus der Schweiz mit Quellenangabe und Link auf Job-Room anzeigen.
>
> Gibt es eine offizielle Schnittstelle (API) oder einen Datenexport für öffentliche Inserate von Job-Room, und unter
> welchen Bedingungen darf man ihn nutzen? Gerne halten wir uns an alle Vorgaben (Quellenangabe, Aktualisierung,
> Löschung abgelaufener Inserate, keine Personendaten).
>
> Freundliche Grüsse
> [Imię i nazwisko], [nazwa serwisu], [strona www]

(PL: pytamy o oficjalny dostęp do ofert Job-Room. Nie jesteśmy pośrednikiem, pokazujemy tylko oferty z linkiem do źródła.)
