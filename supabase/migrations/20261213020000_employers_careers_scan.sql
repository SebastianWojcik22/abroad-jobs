-- Skan stron pracodawców (app careers): kiedy sprawdzono, ile nazw stanowisk widać, czy są dane JobPosting.
alter table public.employers
  add column if not exists careers_checked_at timestamptz,
  add column if not exists careers_roles int,
  add column if not exists careers_jsonld boolean;
