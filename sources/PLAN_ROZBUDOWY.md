# Plan rozbudowy źródeł ofert (od 2026-12-20)

Cel właściciela: dużo więcej źródeł (urzędy pracy, agencje, firmy), lepiej płatne i proste prace. Zablokowane źródło = podajemy powód i szukamy legalnego obejścia, nie odpuszczamy.

Kolejność: 1) Szwajcaria, 2) Islandia, 3) Niemcy w tle.

## Szwajcaria (priorytet)
- [x] ats-discover (PR 105): firmy CH z katalogu w Recruitee/Greenhouse/Personio. Uruchomić w Actions: krok `ats-discover`, po przeglądzie `ats-discover-apply`.
- [ ] SECO / Job-Room (ARBSWISS-304460): 17.12 tylko automatyczne potwierdzenie, brak decyzji. Przypomnienie po ~10 dniach roboczych (ok. 31.12). Obejścia: oferty z Job-Room trafiają też na EURES i do agencji; link do ofert zamiast treści jest dozwolony.
- [ ] Kantonalne urzędy RAV i kantonalne giełdy: sprawdzić robots i regulamin.
- [ ] Więcej firm na refline, Prospective, softgarden, umantis, cvmanager (adaptery po ATS z katalogu: 65 hotelcareer, 48 cvmanager, 20 umantis, 17 dualoo).
- [ ] Agencje CH z maili 17.12: Work Selection, Persigo, yellowshark (czekamy na odpowiedzi).

## Islandia
- [ ] Alfred.is: robots zakazuje /api/*, strony ofert po sprawdzeniu regulaminu. Obejście: pytanie o zgodę lub feed.
- [ ] EURES IS: tylko oficjalny dostęp (nie przenosimy podszywania UA ze starego repo).
- [ ] island.is / Vinnumálastofnun (Directorate of Labour): sprawdzić dane otwarte.

## Niemcy (w tle)
- [ ] Bundesagentur Jobsuche API: robots `Allow: /`. Test w Actions (sesja Claude nie ma dostępu do rest.arbeitsagentur.de). Filtr prostych i dobrze płatnych zawodów.

## Inne
- AT (AMS): robots blokuje tylko `/suche`; sprawdzić mapy stron ofert. DK Jobnet: SPA, brak publicznego API, zapytać o dostęp. IE: niezbadane.
- Koszt: pobieranie 0 zł. Nowe oferty ok. 2–5 zł dziennie przy 1000 ofert (tłumaczenie i opisy).
