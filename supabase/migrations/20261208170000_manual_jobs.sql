-- Oferty dodawane ręcznie z panelu (np. sprawdzone ogłoszenie z grupy / od pracodawcy).
-- Osobne źródło typu 'manual' (wyłączone z automatycznego pobierania).
alter table public.sources drop constraint if exists sources_type_check;
alter table public.sources add constraint sources_type_check
  check (type in ('api', 'rss', 'ats', 'html', 'email', 'manual'));

insert into public.sources (slug, name, type, country, is_enabled, config, license, attribution)
values ('manual', 'Dodane ręcznie (sprawdzone przez właściciela)', 'manual', null, false, '{}'::jsonb,
        'Oferta zweryfikowana ręcznie – link do oryginału w ofercie', 'Oferta dodana ręcznie')
on conflict (slug) do nothing;
