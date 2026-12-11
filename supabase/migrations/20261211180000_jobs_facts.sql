-- Fakty z ogłoszenia do karty oferty: dodatki, grafik, umowa, start (kody + kwoty z ogłoszenia, bez zgadywania).
-- Liczy silnik (app/facts.py) przy przeliczaniu ocen; termin aplikacji z treści trafia do application_deadline.
alter table public.jobs add column if not exists facts jsonb;
