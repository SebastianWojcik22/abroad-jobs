-- KRAZ: surowy rekord z rejestru (format odpowiedzi API nie jest opisany w specyfikacji – trzymamy całość)
-- i data ostatniej synchronizacji (warunki MRPiPS: nie publikować nieaktualnych informacji).
alter table public.agencies add column if not exists kraz_raw jsonb;
alter table public.agencies add column if not exists kraz_synced_at timestamptz;
alter table public.agencies add column if not exists kraz_status text;
