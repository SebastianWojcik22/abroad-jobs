-- Zasada: tylko pewne, realne oferty. Polish Workers: brak potwierdzenia wpisu do KRAZ (administrator strony
-- to osoba fizyczna, oferty mieszane, m.in. IT) -> źródło wyłączone, oferty wycofane do czasu weryfikacji.
update public.sources set is_enabled = false,
  last_error = 'Wyłączone: brak potwierdzenia wpisu do KRAZ – zweryfikować telefonicznie przed ponownym włączeniem'
where slug = 'polishworkers_eu';

update public.jobs set review_status = 'expired', expires_at = coalesce(expires_at, now())
where primary_source_id = (select id from public.sources where slug = 'polishworkers_eu')
  and review_status in ('pending', 'approved');

update public.agencies
set outreach_notes = 'NIEZWERYFIKOWANA: brak wpisu KRAZ w znalezionych materiałach; strona prowadzona przez osobę fizyczną (Koszalin). Źródło wyłączone – zweryfikować przed współpracą.'
where lower(name) = 'polish workers';

-- Wiarygodność potwierdzona w ogłoszeniach/stronach: Silverhand (KRAZ 7822), Eurokontakt (certyfikat Marszałka).
update public.agencies set kraz_id = '7822', outreach_notes = outreach_notes || ' KRAZ nr 7822 (wg ich ogłoszeń; potwierdzić w rejestrze).'
where lower(name) = 'silverhand' and kraz_id is null;
