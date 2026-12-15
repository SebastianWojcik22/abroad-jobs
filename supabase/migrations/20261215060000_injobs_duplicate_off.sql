-- injobs_pl (20261215000000) dubluje istniejące źródło injobs_eu (ta sama agencja, ten sam endpoint i kategoria).
-- Wyłączamy duplikat, zanim pobierze te same ~160 ofert drugi raz. Agencja InJobs już istniała – bez zmian.
update public.sources set is_enabled = false where slug = 'injobs_pl';
