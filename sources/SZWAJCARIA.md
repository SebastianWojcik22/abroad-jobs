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
| Lidl Schweiz, McDonald's, fenaco (LANDI/Volg), refline (ok. 120 firm), The Living Circle, Tenz, SV Group, Tertianum | ✅ od 2026-12-14 | Strony kariery z danymi JobPosting / Personio. Szczegóły w `sources/README.md`. |
| Agrimpuls (projekt EURES, rolnictwo) | 🤝 partner | Pośredniczy w pracy sezonowej na farmach w CH. Kontakt partnerski, bez pobierania automatem. |

## Wniosek do SECO (do wysłania przez właściciela)

### Zasady SECO, pod które dopasowano wniosek (sprawdzone 2026-12-13)
1. **Prawa autorskie**: ogłoszenia z arbeit.swiss/job-room.ch wolno powielać tylko za **uprzednią pisemną zgodą**. Wstawianie ich na inne strony też wymaga zgody. Same linki są dozwolone bez zgody. Źródło: https://www.arbeit.swiss/en/legal-information (sekcja Copyright).
2. **5 dni pierwszeństwa**: oferty objęte obowiązkiem zgłaszania (Stellenmeldepflicht) przez 5 dni roboczych widzą tylko zarejestrowani bezrobotni. Dopiero potem wolno je publikować gdzie indziej. Źródło: https://www.arbeit.swiss/en/employers/faq-on-the-job-registration-requirement
3. **Agencje pośrednictwa** korzystają z Job-Room na podstawie osobnej umowy. My nie jesteśmy agencją.
4. **Oficjalne API** to kanał do *wysyłania* ofert przez pracodawców, nie do ich pobierania. Według FAQ SECO z 2019 kontakt techniczny to jobroom-api@seco.admin.ch, ale aktualna strona kontaktowa (sprawdzone 2026-12-13, https://www.arbeit.swiss/secoalv/en/home/service/kontakt.html) podaje dla Job-Room adres **jobroom@alv.admin.ch**. Główna droga to formularz kontaktowy na arbeit.swiss.
5. **Strona ma ochronę przed botami** i nie scrapujemy jej. Bez zgody nie pobieramy nic.

Co z tego wynika dla wniosku: prosimy o **pisemną zgodę**, wprost pytamy o **tłumaczenie na polski** (to zmiana treści), deklarujemy **przestrzeganie 5 dni**, **link i źródło przy każdej ofercie**, **brak danych osobowych** i **usuwanie wygasłych ofert**. Uczciwie piszemy też, że **dostęp do pełnej listy jest płatny** (abonament). Na wypadek odmowy dajemy **wariant minimum**: sam tytuł, miejsce i link do Job-Room, bez treści.

### Jak wysłać
- Gdzie: formularz https://www.arbeit.swiss/en/contact-form (temat: Job-Room albo „inne”; formularz sam kieruje do właściwego biura). Zamiast formularza albo dodatkowo: mail na **jobroom@alv.admin.ch**.
- Adres zwrotny: **kontakt@getbetterjob.eu** (przekierowanie ImprovMX na Gmail właściciela, patrz `USLUGI.md`). W formularzu wpisz go jako e-mail kontaktowy. Wysyłka maila „jako” kontakt@ z Gmaila nie jest jeszcze skonfigurowana, dlatego formularz jest prostszy.
- Podpis: „Team GetBetterJob”. Jeśli masz firmę lub działalność, dopisz jej nazwę i kraj. Urząd chętniej odpowie podmiotowi niż anonimowi.

### Treść (niemiecki, do wklejenia)

**Betreff:** Anfrage um schriftliche Zustimmung zur Weiterverwendung öffentlicher Stelleninserate aus dem Job-Room

> Guten Tag
>
> Wir betreiben die Website GetBetterJob (https://getbetterjob.eu). Sie zeigt polnischsprachigen Arbeitnehmenden aus der
> EU geprüfte, legale Stellenangebote im Ausland, vor allem Stellen ohne Berufserfahrung (Bau, Gastgewerbe, Lager,
> Reinigung, Produktion). Wir sind keine Arbeitsvermittlung und schliessen keine Arbeitsverträge ab; Bewerbungen gehen
> direkt an den Arbeitgeber. Ein Teil der Angebote ist frei sichtbar, die vollständige Liste ist über ein kostenpflichtiges
> Abonnement zugänglich.
>
> Gemäss Ihren rechtlichen Hinweisen dürfen Inserate von arbeit.swiss nur mit vorheriger schriftlicher Zustimmung
> wiedergegeben werden. Deshalb bitten wir Sie um diese Zustimmung bzw. um Auskunft, unter welchen Bedingungen sie möglich
> ist. Wir würden uns verbindlich an Folgendes halten:
>
> 1. Nur öffentlich sichtbare Inserate; Inserate mit Informationsvorsprung (Stellenmeldepflicht) erst nach Ablauf der
>    5 Arbeitstage.
> 2. Bei jedem Inserat: Quellenangabe «Job-Room / arbeit.swiss (SECO)» und Link auf das Originalinserat.
> 3. Keine Personendaten (keine Namen, E-Mail-Adressen oder Telefonnummern von Kontaktpersonen); für die Bewerbung
>    verweisen wir auf das Originalinserat.
> 4. Übersetzung bzw. Zusammenfassung ins Polnische ohne inhaltliche Änderungen; Lohnangaben nur, wenn sie im Inserat
>    stehen, deutlich als solche gekennzeichnet. Ist eine Übersetzung nicht erlaubt, zeigen wir nur Titel, Ort und Link.
> 5. Tägliche Aktualisierung; abgelaufene oder gelöschte Inserate entfernen wir innerhalb von 24 Stunden.
> 6. Keine automatisierte Abfrage der Website ohne Ihre Zustimmung; gerne nutzen wir eine von Ihnen vorgesehene
>    Schnittstelle oder einen Datenexport in dem von Ihnen gewünschten Umfang und Rhythmus.
>
> Falls eine Weiterverwendung der Inhalte nicht möglich ist: Wäre es zulässig, nur Stellentitel, Ort und einen Link auf das
> Inserat im Job-Room anzuzeigen?
>
> Gerne beantworten wir weitere Fragen oder unterzeichnen eine Vereinbarung.
>
> Freundliche Grüsse
> Team GetBetterJob
> https://getbetterjob.eu · kontakt@getbetterjob.eu

### Po polsku (żebyś wiedział, co wysyłasz)
Prosimy o pisemną zgodę na pokazywanie publicznych ofert z Job-Room. Obiecujemy:
1. tylko oferty publiczne, a te z pierwszeństwem dla bezrobotnych dopiero po 5 dniach roboczych;
2. przy każdej ofercie źródło i link do oryginału;
3. żadnych danych osobowych;
4. tłumaczenie bez zmian treści, a stawka tylko wtedy, gdy jest w ogłoszeniu (jeśli tłumaczyć nie wolno, pokażemy sam tytuł, miejsce i link);
5. codzienną aktualizację i usuwanie wygasłych ofert w 24 h;
6. żadnego pobierania automatem bez zgody, tylko ich kanałem.

Piszemy uczciwie, że pełna lista jest w płatnym abonamencie. Jeśli nie zgodzą się na treść, pytamy, czy wolno pokazać sam tytuł, miejsce i link.
