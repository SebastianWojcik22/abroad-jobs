-- Kursy NBP i ustawienia krajów są danymi publicznymi (kursy walut, nazwy, flagi, godziny etatu).
-- Bez odczytu anon/subskrybent strona sprzedażowa i /premium nie przeliczały stawek na złotówki.
create policy "public read" on public.fx_rates for select to anon, authenticated using (true);
create policy "public read" on public.country_settings for select to anon, authenticated using (is_enabled);
grant select on public.fx_rates, public.country_settings to anon;
