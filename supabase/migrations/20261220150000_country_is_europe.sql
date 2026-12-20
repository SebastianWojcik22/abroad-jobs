-- Filtr „Europa / poza Europą” na stronie (/pl i /premium).
-- Obszar trzymamy w bazie (edytowalny z panelu: Ustawienia → kraje), nie w kodzie.
alter table public.country_settings add column if not exists is_europe boolean not null default true;

-- Pierwsze kraje spoza Europy (zakres: cały świat). Oferty z nich dopiero po licencji/źródłach.
insert into public.country_settings (country, name_pl, flag, currency, hours_per_week, hours_assumption_note, is_europe) values
  ('AU', 'Australia', '🇦🇺', 'AUD', 38, 'Założenie: 38 h/tydz. (National Employment Standards)', false),
  ('NZ', 'Nowa Zelandia', '🇳🇿', 'NZD', 40, 'Założenie: 40 h/tydz.', false),
  ('CA', 'Kanada', '🇨🇦', 'CAD', 40, 'Założenie: 40 h/tydz.', false)
on conflict (country) do nothing;
