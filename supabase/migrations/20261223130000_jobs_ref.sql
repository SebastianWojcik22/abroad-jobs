-- Krótki numer oferty (Seba 23.12.2026: „wewnętrzne ID, żeby łatwo je odnajdywać”).
-- Kolejne liczby nadaje baza – istniejącym ofertom (uzupełnienie niżej) i każdej nowej (domyślna wartość).
-- W panelu i w rozmowach: „#12345”. uuid (id) zostaje kluczem; ref służy tylko do wyszukiwania.
-- Bez przepisywania tabeli: pierwsza wersja (kolumna identity) przekraczała limit czasu na produkcji,
-- bo ALTER przepisywał całą tabelę jobs pod blokadą, w czasie pracy codziennego przebiegu.
set statement_timeout = 0;
set lock_timeout = '5s'; -- czekanie na blokadę wstrzymuje też odczyty strony; deploy-db ponawia próbę
create sequence if not exists public.jobs_ref_seq;
alter table public.jobs add column if not exists ref bigint;
alter sequence public.jobs_ref_seq owned by public.jobs.ref;
alter table public.jobs alter column ref set default nextval('public.jobs_ref_seq');
update public.jobs set ref = nextval('public.jobs_ref_seq') where ref is null;
create unique index if not exists jobs_ref_key on public.jobs (ref);
