-- Twarde wymagania z ogłoszenia (silnik: app/requirements.py), np. {studia, "prawo jazdy C/CE/D", "niemiecki B2"}.
-- Pokazywane w panelu przy ofercie, żeby nie trzeba było otwierać oryginału przy akceptacji.
alter table public.jobs add column if not exists requirements text[];
