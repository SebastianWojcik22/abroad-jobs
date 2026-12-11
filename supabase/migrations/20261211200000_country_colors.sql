-- Kolor kraju na stronie: znacznik kraju na karcie oferty i w filtrze „Kraj”.
-- Edytowalny z panelu (Ustawienia → kraje). Ciemne odcienie, żeby tekst był czytelny na jasnym tle.
alter table public.country_settings add column if not exists color text;
alter table public.country_settings drop constraint if exists country_settings_color_hex;
alter table public.country_settings
  add constraint country_settings_color_hex check (color is null or color ~ '^#[0-9a-fA-F]{6}$');

update public.country_settings c
set color = v.color
from (values
  ('DE', '#92400e'), -- bursztyn
  ('NL', '#c2410c'), -- pomarańcz
  ('NO', '#b91c1c'), -- czerwień
  ('AT', '#a21caf'), -- fuksja
  ('BE', '#6d28d9'), -- fiolet
  ('FR', '#4338ca'), -- indygo
  ('IS', '#0e7490'), -- cyjan
  ('FO', '#0f766e'), -- morski
  ('DK', '#be123c'), -- róż
  ('CH', '#57534e'), -- kamień
  ('IE', '#15803d'), -- zieleń
  ('FI', '#0369a1'), -- błękit
  ('LU', '#475569'), -- łupek
  ('SE', '#a16207')  -- żółć
) as v(country, color)
where c.country = v.country and c.color is null;
