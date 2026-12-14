-- Belgia: forem_be wyłączone. robots.txt www.odwb.be (i leforem-digitalwallonia.opendatasoft.com) ma
-- "User-agent: * / Disallow: /api/" (sprawdzone 2026-12-14), więc endpoint exports/json jest dla nas zamknięty.
-- Nie obchodzimy blokady. Ponowne włączenie dopiero po zmianie robots.txt albo pisemnej zgodzie Le Forem/ODWB.
-- Źródło nie pobrało ani jednej oferty (raw_jobs = 0), więc nic nie trzeba wygaszać.
update public.sources
set is_enabled = false,
    robots_ok = false,
    robots_checked_at = now(),
    last_error = 'Wyłączone 2026-12-14: robots.txt odwb.be zabrania /api/ dla wszystkich robotów. Czeka na zgodę Le Forem/ODWB.'
where slug = 'forem_be' and is_enabled;

-- Przebiegi anulowane w GitHub Actions zostały jako 'running' – zamykamy jako 'failed' (silnik robi to też sam).
update public.ingest_runs
set status = 'failed',
    completed_at = coalesce(completed_at, now()),
    errors = coalesce(errors, '{}'::jsonb) || jsonb_build_object('_przebieg', 'Przerwany bez zakończenia, zamknięty automatycznie')
where status = 'running' and started_at < now() - interval '6 hours';
