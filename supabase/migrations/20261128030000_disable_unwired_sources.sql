-- Źródła bez gotowego adaptera / klucza wyłączone, żeby panel nie pokazywał ich jako działających.
-- Włączysz je z panelu (Źródła), gdy adapter i klucz będą gotowe.
update public.sources set is_enabled = false
where slug in ('adzuna_no', 'adzuna_de', 'adzuna_at', 'jobtech_se', 'iceland_stub');
